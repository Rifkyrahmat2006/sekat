"""Server SSH kecil untuk uji: python ssh_server.py PORT KUNCI_HOST AUTHORIZED_KEYS SANDI"""
import asyncio
import sys

import asyncssh

port, host_key, authorized, password = sys.argv[1:]


class Server(asyncssh.SSHServer):
    def password_auth_supported(self):
        return True

    def validate_password(self, username, given):
        return given == password

    def connection_requested(self, *_):
        return True


async def main():
    await asyncssh.create_server(Server, "127.0.0.1", int(port), server_host_keys=[host_key],
                                 authorized_client_keys=authorized)
    await asyncio.Event().wait()


asyncio.run(main())
