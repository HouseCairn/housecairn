# Paperless-ngx

Whether a home receives its documents from [Paperless-ngx](https://docs.paperless-ngx.com/),
at `/h/<home id>/paperless/`, from the **Paperless-ngx** row of the Home group of
[Advanced settings](more-advanced.md). It is off until a manager turns it on.

- **Receive documents from Paperless-ngx** turns the connection on or off.
- **Address of Paperless-ngx** is where Paperless is, for example
  `https://paperless.example.com`; it is needed to turn on, since each paper links to its
  document there.
- **Save** keeps both. A member or a view-only member sees whether it is on, and changes
  nothing.

Once it is on, **In Paperless-ngx** gives a manager what to set there: the address the
webhook sends to, its parameters and its header. The steps are in the
[Integrations](../integrations/index.md) page, under *Paperless-ngx*.

A document received shows in the **Papers** block of the [equipment](item.md) it was sent
for, or of the [home](home.md), with its title, its type when one was sent, *Paperless-ngx*
and the day it came. It opens in Paperless, in a new tab; HouseCairn keeps its number, never
the file. **Take away** removes the paper; the document stays in Paperless, and the paper
comes back the next time Paperless sends the document, at its next change; to keep it out,
empty the `HouseCairn` field of the document in Paperless. While the connection is off, the
papers already received stay, and nothing new comes in.
