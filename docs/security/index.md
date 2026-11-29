# Security

HouseCairn sends no telemetry, makes no outgoing connection unless you
configure one, and loads no resource from another host. Its images are
signed, and vulnerabilities are reported privately.

The [threat model](threat-model.md) says what HouseCairn protects and how, the
[ASVS checklist](asvs.md) gives the state of each requirement of the OWASP ASVS
5.0 Levels 1 and 2, [Cryptography](cryptography.md) lists every algorithm and
key, [Data](data.md) the kinds of data, where they live and how long, and [Logs](logging.md) the process log and the audit log, with every audit action.

```{toctree}
:maxdepth: 1

threat-model
asvs
cryptography
data
logging
verify-image
reporting
```
