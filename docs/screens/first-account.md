# First account

The page that creates the first administrator of a new instance. It exists only while the instance
has no administrator; otherwise it answers 404. The sign-in page links to it while it is open.

HouseCairn writes a **setup code** in its log at each start (see [First
start](../getting-started/first-start.md)). The code is random, works once and expires after one
hour.

- **Setup code**: as written in the log; case, spaces and hyphens do not matter. A wrong, expired
  or used code gets the same answer.
- **Your name**: how the members of your homes will see you.
- **Email address** and **Password**, twice.

**Create the administrator** creates the account, uses the code up, signs you in and opens the
first step of [Add a home](new-home.md). The administration of the instance is in **More**. A code
refused because of the address or the password stays usable until it expires. After a few tries in
a minute the page answers "Too many requests".
