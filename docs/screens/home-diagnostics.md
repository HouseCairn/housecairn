# Diagnostics of the home

The property diagnostics the home has had, listed under **Diagnostics** on the
[page of the home](home.md), newest first: its type, its result, the day it was made, and for
the newest of each type the day it is valid until, with **Runs out soon** (within 90 days of its
end) or **Expired**. Every member reads the list; **Add a diagnostic** and **Edit** are for
managers and members.

**Add a diagnostic** opens `/h/<home id>/diagnostics/new/`.

| Field | Content |
| --- | --- |
| Type | Energy performance (DPE), Electrical installation, Gas installation or Other. |
| Name | For Other only: what it is, 120 characters at most. |
| Made on | Required, not in the future. |
| Result | The class of a DPE, a letter from A to G, or a few words (60 characters). |
| Remind me before it runs out | Makes the task that renews the diagnostic, due 60 days before it runs out, today at the earliest. |

**When it runs out** is worked out from the date and from the validity the
[library of tasks](task-templates.md) gives: ten years for a DPE (a DPE made before 1 July 2021 ends at the limit set by French law, 31 December 2022 if made from 2013 to 2017 and 31 December 2024 if made from 2018 to 30 June 2021, when that comes first), three years for the electrical
and the gas installation (the shorter validity, that of a sale). They are the rules of France,
each with its official source and the day it was read in the library; elsewhere, follow the rules
of your country. A diagnostic of type Other has no end. Only the newest diagnostic of a type says
when it runs out: an older one was renewed.

The reminder is an ordinary task that comes back after each time it is done; deleting the
diagnostic does not delete it. The report itself is kept as a paper of the home, under
**Papers** on the same page.

**Delete this diagnostic**, on the edit page, asks first. The report, if you kept it, stays.
