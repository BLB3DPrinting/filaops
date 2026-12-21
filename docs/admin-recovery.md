# Offline administrator recovery

Use a private server console. Enroll before a lockout. A browser user cannot
run the command. Anyone who controls Docker can also control the database.
Restrict Docker, the server account, backups and remote administration to
trusted server operators. Do not share a signed-in server desktop.

## Separate the server from workstations

The optional docker-compose.server.yml file requires Docker Compose with
support for !reset and !override. Test the installed version on the server.

1. Set a unique DB_PASSWORD and SECRET_KEY in the private server configuration.
   Preserve the existing secrets when upgrading an installation.
2. Set FRONTEND_URL to the HTTPS origin that the workstations use.
3. Run `python scripts/ci/check_server_compose.py` from the project root.
   This checks a generated configuration. It does not start a server.
4. Use both Compose files, in this order, for all server operations.
   Verify `docker compose -f docker-compose.yml -f docker-compose.server.yml config --quiet`.
   Do not share the rendered configuration. It contains secrets.
5. Configure a trusted HTTPS reverse proxy on the same host. Send web traffic
   to 127.0.0.1 port 18432. Only allow the shop network to reach HTTPS.
   The override does not install a proxy, certificate or firewall.
6. After deployment, confirm the database and API have no published ports.
   Verify the browser can sign in over HTTPS from a standard workstation.
   Confirm the workstation cannot manage the server, use its Docker socket,
   access server files or connect to the database directly.

The base Compose file alone uses different port bindings. Test upgrades
and backup restoration before changing an existing installation.

## Enroll

Use a private terminal without session recording or screen sharing.
Run the following command on the server with the new backend and migration 107.

```sh
docker compose -f docker-compose.yml -f docker-compose.server.yml exec backend python -m scripts.admin_recovery enroll
```

Enter the active administrator email and current password. Store the displayed
code in an offline vault. Clear the terminal scrollback. The code expires
after 365 days. Renew before expiration. New enrollment invalidates the old
code. Re-enroll after password or email changes and after database restoration.
A restored backup can restore the earlier verifier and session state.

## Recover

```sh
docker compose -f docker-compose.yml -f docker-compose.server.yml exec backend python -m scripts.admin_recovery recover
```

Enter the email, saved code and a different password twice. Use 8 to 100
characters with uppercase, lowercase, a digit and a special character.
After success, sign in and enroll again. The old code, previous sessions
and pending or approved reset requests no longer work. Review the audit log
for OFFLINE_RECOVERY_ENROLLED, OFFLINE_RECOVERY_COMPLETED and
OFFLINE_RECOVERY_DENIED. Restrict and retain audit logs outside the container.

If the holder has no valid code, use a second authorized administrator or
the configured email approval workflow. A forgotten password cannot enroll
a new code. The public request confirmation does not prove email delivery.
Test the mail service and approval mailbox before relying on them.

## Rollback

Use a tested server backup. Keep workstations disconnected during rollback.
Downgrading past migration 107 removes enrollment and session invalidation
state. Rotate signing secrets, invalidate existing sessions and verify access
before reconnecting users.
