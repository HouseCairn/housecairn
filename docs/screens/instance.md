# Instance administration

The page of the administrator of the instance, reached from **More** when your account is an
administrator. Anyone else gets a 404. You run the instance here and read no home: the page shows
counts and invitations, never a home, a task or a document (see [Instance
administrator](../administration/instance.md)).

Tabs switch between the **Overview**, the **Settings**, the **Sign-in providers** and the
**Instance activity log**. **Files of the homes** is a page of the overview, reached by its link.

- **Overview**: the number of accounts, whether open sign-up is on, whether outgoing email is
  configured and the sign-in providers offered.
- **Invite someone to the instance**: an email address; the person receives a link that works
  once, creates their account and then their own home. The form is hidden when the instance cannot
  send email. **Send again** makes a new link and **Revoke** cancels it.
- **Homes locked by a removed provider**: when the instance stops offering a provider that some
  homes require, nobody can open them. **Remove these requirements** clears the rule of every such
  home at once.
- **Accounts** opens the administration site, where accounts are deactivated, deleted and made
  administrators. The only administrator, and the only manager of a home with other members,
  cannot be deleted.
- **Instance activity log**: administration actions, invitations, accounts created or erased, homes
  unlocked or deleted (without the name), and the sign-ins refused each hour for addresses without
  an account (never the addresses). Nothing about the inside of a home, nor the sign-ins of an
  account ([Account activity](account-activity.md)).
