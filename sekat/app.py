"""Tampilan Sekat (GTK4 + libadwaita)."""
import dataclasses
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__, core, secrets  # noqa: E402
from .core import KIND_LABELS, KINDS, Profile, SekatError, Session, Store  # noqa: E402

APP_ID = "local.sekat.Sekat"


class Editor(Adw.Dialog):
    def __init__(self, window, profile, is_new):
        super().__init__(title="Profil baru" if is_new else "Ubah profil",
                         content_width=480, content_height=620)
        self.window, self.profile, self.is_new = window, profile, is_new
        self.browsers = list(core.installed_browsers().items())

        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        cancel = Gtk.Button(label="Batal")
        cancel.connect("clicked", lambda *_: self.close())
        save = Gtk.Button(label="Simpan", css_classes=["suggested-action"])
        save.connect("clicked", self.on_save)
        header.pack_start(cancel)
        header.pack_end(save)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay()
        page = Adw.PreferencesPage()
        self.toasts.set_child(page)
        view.set_content(self.toasts)
        self.set_child(view)

        basic = Adw.PreferencesGroup()
        self.name = Adw.EntryRow(title="Nama profil", text=profile.name)
        self.url = Adw.EntryRow(title="Halaman awal", text=profile.url)
        self.browser = Adw.ComboRow(
            title="Peramban", model=Gtk.StringList.new([b[1][0] for b in self.browsers]))
        keys = [b[0] for b in self.browsers]
        if profile.browser in keys:
            self.browser.set_selected(keys.index(profile.browser))
        for row in (self.name, self.url, self.browser):
            basic.add(row)
        page.add(basic)

        self.conn = Adw.PreferencesGroup(title="Sambungan")
        self.kind = Adw.ComboRow(
            title="Lewat", model=Gtk.StringList.new([KIND_LABELS[k] for k in KINDS]))
        self.kind.set_selected(KINDS.index(profile.kind))
        self.host = Adw.EntryRow(title="Alamat server", text=profile.host)
        self.port = Adw.EntryRow(title="Port", text=str(profile.port or ""),
                                 input_purpose=Gtk.InputPurpose.DIGITS)
        self.user = Adw.EntryRow(title="Pengguna", text=profile.user)
        self.key = Adw.EntryRow(title="File kunci SSH (opsional)", text=profile.key)
        pick = Gtk.Button(icon_name="document-open-symbolic", valign=Gtk.Align.CENTER,
                          tooltip_text="Pilih file kunci", css_classes=["flat"])
        pick.connect("clicked", self.on_pick)
        self.key.add_suffix(pick)
        self.secret = Adw.PasswordEntryRow()
        for row in (self.kind, self.host, self.port, self.user, self.key, self.secret):
            self.conn.add(row)
        page.add(self.conn)

        try:
            self.secret.set_text("" if is_new and not profile.name else secrets.get(profile.id))
        except SekatError as e:
            self.toasts.add_toast(Adw.Toast(title=str(e)))
        self.kind.connect("notify::selected", self.refresh)
        self.refresh()

    def refresh(self, *_):
        kind = KINDS[self.kind.get_selected()]
        remote = kind in ("ssh", "socks", "http")
        for row in (self.host, self.port, self.user):
            row.set_visible(remote)
        self.key.set_visible(kind == "ssh")
        self.secret.set_visible(kind != "direct")
        self.port.set_title("Port (kosong = bawaan)" if kind == "ssh" else "Port")
        self.secret.set_title({"vless": "Tautan vless://", "ssh": "Sandi atau frasa kunci (opsional)"}
                              .get(kind, "Sandi (opsional)"))
        self.conn.set_description({
            "direct": "Memakai internet laptop apa adanya. Hanya cookie dan login yang terpisah.",
            "ssh": "Boleh memakai nama server dari ~/.ssh/config, misalnya nama singkatnya.",
            "vless": "Tempel tautan lengkap dari penyedia. Disimpan di brankas kata sandi.",
            "socks": "Bisa menempel host:port:pengguna:sandi langsung di Alamat server.",
            "http": "Bisa menempel host:port:pengguna:sandi langsung di Alamat server.",
        }[kind])

    def on_pick(self, *_):
        def done(dialog, result):
            try:
                self.key.set_text(dialog.open_finish(result).get_path() or "")
            except GLib.Error:
                pass
        Gtk.FileDialog(title="Pilih kunci SSH").open(self.window, None, done)

    def on_save(self, *_):
        try:
            kind = KINDS[self.kind.get_selected()]
            host, port = self.host.get_text().strip(), self.port.get_text().strip()
            user, secret = self.user.get_text(), self.secret.get_text()
            if kind in ("socks", "http") and ":" in host:
                found, host, port, new_user, new_secret = core.parse_proxy(host)
                kind = found or kind
                user, secret = new_user or user, new_secret or secret
            try:
                port = int(port or 0)
            except ValueError:
                raise SekatError("Port harus berupa angka.") from None
            if not self.browsers:
                raise SekatError("Pasang Chrome, Brave, atau Chromium dulu.")
            new = dataclasses.replace(
                self.profile, name=self.name.get_text(), url=self.url.get_text(), kind=kind,
                host=host, port=port, user=user, key=self.key.get_text().strip(),
                browser=self.browsers[self.browser.get_selected()][0])
            secret = "" if kind == "direct" else secret.strip() if kind == "vless" else secret
            new.validate(secret)
            if secret or not self.is_new:
                secrets.put(new.id, new.name, secret)
            self.window.store.put(new)
        except SekatError as e:
            self.toasts.add_toast(Adw.Toast(title=str(e)))
            return
        self.window.rebuild()
        self.close()


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Sekat", default_width=620, default_height=560)
        self.store = Store()
        self.sessions, self.rows, self.testing = {}, {}, set()

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="Profil baru")
        add.connect("clicked", lambda *_: self.edit())
        header.pack_start(add)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay()
        view.set_content(self.toasts)
        self.set_content(view)
        self.rebuild()
        self.connect("close-request", self.on_close)
        GLib.timeout_add(700, self.on_tick)

    # ----- daftar -----
    def rebuild(self):
        self.rows = {}
        if not self.store.profiles:
            button = Gtk.Button(label="Buat profil", halign=Gtk.Align.CENTER,
                                css_classes=["pill", "suggested-action"])
            button.connect("clicked", lambda *_: self.edit())
            self.toasts.set_child(Adw.StatusPage(
                icon_name=APP_ID, title="Belum ada profil",
                description="Setiap profil punya login, cookie, dan jalur internet sendiri.",
                child=button))
            return
        page, group = Adw.PreferencesPage(), Adw.PreferencesGroup()
        for profile in self.store.profiles:
            group.add(self.make_row(profile))
        page.add(group)
        self.toasts.set_child(page)

    def make_row(self, profile):
        row = Adw.ActionRow(title=profile.name, use_markup=False)
        row.add_prefix(Adw.Avatar(size=36, text=profile.name, show_initials=True))
        spinner = Adw.Spinner(valign=Gtk.Align.CENTER)
        button = Gtk.Button(valign=Gtk.Align.CENTER, width_request=84)
        button.connect("clicked", lambda *_: self.toggle(profile))
        more = Gtk.MenuButton(icon_name="view-more-symbolic", valign=Gtk.Align.CENTER,
                              css_classes=["flat"], tooltip_text="Pilihan lain")
        menu, actions = Gio.Menu(), Gio.SimpleActionGroup()
        for key, label, handler in (("test", "Tes sambungan", self.test),
                                    ("edit", "Ubah", self.edit),
                                    ("copy", "Duplikat", self.duplicate),
                                    ("delete", "Hapus", self.delete)):
            action = Gio.SimpleAction.new(key, None)
            action.connect("activate", lambda *_, h=handler: h(profile))
            actions.add_action(action)
            menu.append(label, f"row.{key}")
        more.set_menu_model(menu)
        row.insert_action_group("row", actions)
        for widget in (spinner, button, more):
            row.add_suffix(widget)
        self.rows[profile.id] = (profile, row, spinner, button, actions)
        self.refresh_row(profile.id)
        return row

    def refresh_row(self, profile_id):
        if profile_id not in self.rows:
            return
        profile, row, spinner, button, actions = self.rows[profile_id]
        session = self.sessions.get(profile_id)
        state = session.state if session else "closed"
        busy = profile_id in self.testing
        text = KIND_LABELS[profile.kind]
        if profile.host and profile.kind not in ("direct", "vless"):
            text += f" · {profile.host}"
        if state == "connecting":
            text = "Menyambungkan…"
        elif state == "reconnecting":
            text = "Jalur putus, menyambung ulang. Internet profil ini ditahan."
        elif state == "open":
            text = "Terbuka" + (f" · IP {session.info[0]} ({session.info[1]})" if session.info else "")
        elif busy:
            text = "Menguji sambungan…"
        row.set_subtitle(text)
        spinner.set_visible(state in ("connecting", "reconnecting") or busy)
        button.set_label("Buka" if state == "closed" else "Batal" if state == "connecting" else "Tutup")
        button.set_css_classes(["suggested-action"] if state == "closed" else [])
        button.set_sensitive(not busy)
        for key in ("test", "edit", "delete"):
            actions.lookup_action(key).set_enabled(state == "closed" and not busy)

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, use_markup=False, timeout=6))

    def alert(self, title, body):
        dialog = Adw.AlertDialog(heading=title, body=body)
        dialog.add_response("ok", "Mengerti")
        dialog.present(self)

    # ----- tindakan -----
    def edit(self, profile=None):
        Editor(self, profile or Profile(), profile is None).present(self)

    def duplicate(self, profile):
        copy = Profile(**(dataclasses.asdict(profile) | {"id": Profile().id,
                                                         "name": profile.name + " (salinan)"}))
        try:
            secret = secrets.get(profile.id) if profile.kind != "direct" else ""
            if secret:
                secrets.put(copy.id, copy.name, secret)
            self.store.put(copy)
        except SekatError as e:
            self.toast(str(e))
        self.rebuild()

    def delete(self, profile):
        dialog = Adw.AlertDialog(
            heading=f"Hapus “{profile.name}”?",
            body="Login dan cookie profil ini dipindahkan ke Tempat Sampah.")
        dialog.add_response("no", "Batal")
        dialog.add_response("yes", "Hapus")
        dialog.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_dialog, response):
            if response != "yes" or profile.id in self.sessions:
                return
            try:
                if core.profile_in_use(profile.dir):
                    raise SekatError("Peramban profil ini masih terbuka. Tutup jendelanya dulu.")
                if profile.dir.exists():
                    Gio.File.new_for_path(str(profile.dir)).trash(None)
                secrets.put(profile.id, profile.name, "")
                self.store.remove(profile)
            except (SekatError, GLib.Error) as e:
                self.toast(f"Belum terhapus: {getattr(e, 'message', e)}")
            self.rebuild()
        dialog.connect("response", done)
        dialog.present(self)

    def toggle(self, profile):
        session = self.sessions.get(profile.id)
        if session:
            self.end(session)
            return
        try:
            session = Session(profile, secrets.get(profile.id) if profile.kind != "direct" else "")
            session.start()
        except (SekatError, OSError) as e:
            self.alert("Belum bisa dibuka", str(e))
            return
        self.sessions[profile.id] = session
        self.refresh_row(profile.id)
        self.in_background(session.verify, lambda error: self.ready(session, error))

    def ready(self, session, error):
        if session.stopped:
            return
        try:
            if error:
                raise error
            session.open_browser()
        except (SekatError, OSError) as e:
            self.end(session)
            self.alert("Belum bisa dibuka", str(e))
        self.refresh_row(session.profile.id)

    def end(self, session):
        session.stopped = True
        if self.sessions.get(session.profile.id) is session:
            del self.sessions[session.profile.id]
        self.refresh_row(session.profile.id)
        # Menutup peramban bisa beberapa detik; jangan bekukan jendela.
        self.in_background(session.stop, lambda _error: None)

    def test(self, profile):
        tunnel, result = None, []
        try:
            if profile.kind != "direct":
                tunnel = core.Tunnel(profile, secrets.get(profile.id))
                tunnel.start()
        except (SekatError, OSError) as e:
            self.alert("Sambungan gagal", str(e))
            return
        self.testing.add(profile.id)
        self.refresh_row(profile.id)

        def work():
            try:
                if tunnel:
                    tunnel.wait_ready()
                    result.extend(tunnel.check())
                else:
                    result.extend(core.check_internet())
            finally:
                if tunnel:
                    tunnel.stop()

        def done(error):
            self.testing.discard(profile.id)
            self.refresh_row(profile.id)
            if error:
                self.alert("Sambungan gagal", str(error))
            else:
                self.toast(f"Berhasil. Internet melihat IP {result[0]} ({result[1]}).")
        self.in_background(work, done)

    @staticmethod
    def in_background(work, done):
        def run():
            error = None
            try:
                work()
            except Exception as e:  # diteruskan ke tampilan
                error = e if isinstance(e, SekatError) else SekatError(f"Gangguan tak terduga: {e}")
            GLib.idle_add(lambda: done(error) and False)
        # Bukan daemon: penutupan peramban harus tuntas sebelum aplikasi keluar.
        threading.Thread(target=run).start()

    def on_tick(self):
        for profile_id, session in list(self.sessions.items()):
            if not session.tick():
                del self.sessions[profile_id]
            self.refresh_row(profile_id)
        return True

    def on_close(self, *_):
        if not self.sessions:
            return False
        dialog = Adw.AlertDialog(
            heading="Tutup semua profil?",
            body=f"{len(self.sessions)} profil masih terbuka dan akan ikut ditutup.")
        dialog.add_response("no", "Batal")
        dialog.add_response("yes", "Tutup semua")
        dialog.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_dialog, response):
            if response == "yes":
                for session in list(self.sessions.values()):
                    self.end(session)
                self.close()
        dialog.connect("response", done)
        dialog.present(self)
        return True


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_startup(self):
        Adw.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ID)
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        theme.add_search_path(str(core.ROOT / "data/icons"))

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()


def main():
    if "--version" in sys.argv[1:]:
        print(f"Sekat {__version__}")
        return 0
    return App().run(sys.argv)
