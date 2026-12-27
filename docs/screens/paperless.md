# Paperless-ngx

Whether a home receives its documents from [Paperless-ngx](https://docs.paperless-ngx.com/), from
the **Paperless-ngx** row of the Home group of [Advanced settings](more-advanced.md). It is off
until a manager turns it on; a member or a person who only reads sees whether it is on and changes
nothing.

- **Receive documents from Paperless-ngx** turns the connection on or off.
- **Address of Paperless-ngx** is where Paperless is, for example `https://paperless.example.com`;
  it is needed to turn on.
- **Save** keeps both.

Once on, **In Paperless-ngx** gives a manager what to set in Paperless; the steps are in
[Integrations](../integrations/index.md). A document received shows in the **Papers** block of the
[equipment](item.md) it was sent for, or of the [home](home.md), and opens in Paperless;
HouseCairn keeps its number, never the file.

**Take away** removes the paper; the document stays in Paperless and comes back the next time
Paperless sends it. To keep it out, empty the `HouseCairn` field of the document in Paperless.
While the connection is off, papers already received stay and nothing new comes in.
