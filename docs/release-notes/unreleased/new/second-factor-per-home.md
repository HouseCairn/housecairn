---
orphan: true
nosearch: true
---

- **Second factor required per home.** On **Household**, an owner whose account has a second
  factor can require one of every member: an authenticator app or a passkey, recovery codes
  alone do not count. A member without one is sent to add one, keeps their other homes, and
  their tokens and phone connections stop opening that home; the home leaves the calendar
  feeds. While a home requires one, the last app or passkey of a member cannot be removed.
  In the API, `requires_second_factor` reads the rule and, for an owner signed in, sets it; a
  home refused for it answers `second_factor_required`. The rule is in the archive of the
  home, as the sign-in provider: a restored home requires a second factor again, and an
  archive made by 0.6.0 or earlier restores a home that requires none; the export format
  stays version 4. See [Household](../../../screens/household.md#second-factor).
