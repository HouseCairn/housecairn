---
orphan: true
nosearch: true
---

- **Security: invitation and password reset links masked in the logs.** Until now only the
  address of a calendar feed was masked. The links of home and instance invitations, of email
  confirmation and of password reset, and the code of a sign-in provider's callback, were
  written in clear in the access log and in the warning of a 4xx answer; whoever could read
  those logs could use a link before the person it was sent to. They are now masked in every
  log of the application, the Referer and tracebacks included
  ([Logging](../../../security/logging.md)). **If you keep logs from earlier releases**, they
  may hold links that still work: revoke the pending invitations and send them again, or wait
  for them to expire, and delete or restrict those logs. A password reset link stops working
  three days after it was sent, or once the password has changed. Your reverse proxy writes these addresses too: see
  [Logs and the addresses that carry a secret](../../../administration/reverse-proxy.md#logs-and-the-addresses-that-carry-a-secret).
- **Every new account is in the audit log of the instance.** The entry "Account created" is now
  written for each way an account is created (open sign-up, sign-in provider, setup screen,
  invitation, `manage.py createsuperuser`), with the way it came in and nothing else.
