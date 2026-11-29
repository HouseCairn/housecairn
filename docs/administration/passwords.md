# Password policy

A password is checked when it is set, by the same validators everywhere: sign-up, changing
or setting a password, the reset link, the invitation pages, the first-account screen
(`/setup/`) and the commands `manage.py createsuperuser` and `manage.py changepassword`.
The validators, in this order:

1. Django's similarity validator: not too close to the address or the name of the account.
2. At least 12 characters. There is no maximum, no composition rule and no expiry.
3. Not one of Django's 20,000 most common passwords.
4. Not made only of digits.
5. **No word tied to the instance or the account** (below).

A password that fails says why in the page, in English or French. Nothing else is read: no
word list leaves the instance, no address is called, and a password is never kept, logged or
sent anywhere.

## Words tied to the instance or the account

Reasons: a password built on the name of the product, of the instance, of a person or of a
house is the first one a person who knows the household tries, and one that the common
password list cannot know.

HouseCairn refuses a password that contains one of these words:

| Source | Words taken |
| --- | --- |
| The product | `housecairn` |
| The instance | The name of the instance (**Instance administration, Settings**, or `HOUSECAIRN_INSTANCE_NAME`) |
| The public address | The host of `HOUSECAIRN_SITE_URL`: every label but the last, so `home.example.com` gives `home` and `example`, never `com`. A bare IP address gives nothing. |
| The address of the account | The part before the `@` and the domain, cut as above |
| The display name | The name the person chose |
| The homes of the account | The name of each home the account belongs to when the password is set |

How a value gives words and how they are compared:

- A **word** is each run of letters and digits in the value, and the value with its
  separators removed (`jo.li` gives `jo`, `li` and `joli`). A word of fewer than **4
  characters** is dropped, so `Sam` and `com` are never looked for.
- The comparison ignores **case** and **accents** (`Hélène` and `HELENE` are the same) on both
  sides.
- It also reads **simple leetspeak**: `0` is `o`, `3` is `e`, `4` is `a`, `5` is `s`, `7` is
  `t`, `@` is `a`, `$` is `s`, `!` is `i`, and `1` is both `i` and `l`. `h0usec4irn` is
  `housecairn`.
- The password is also compared with its separators removed, so `house-cairn` and `house cairn`
  are `housecairn`.
- A password is refused when it **contains** a word, anywhere in it. A fragment of a word is
  not the word: `cairn` is fine, `housecairn` is not.

The threshold of 4 characters is a trade. Three letters occur by chance in the 12 characters or
more every password has, and refusing them would turn away sound passwords for a coincidence;
four letters is the shortest fragment that still names something (a first name, a street, a
host). A longer threshold would let a short first name through. The common words that remain
at four characters (`home`, `mail`) only matter when they are the name of a home, an instance
or a domain of the account.

The message is the same whichever word matched, and never quotes a word, a name or an address.
It cannot tell a person anything about another account: the words come only from the account
being set and from the instance.

### What the check does not do

- **Existing passwords are not invalidated.** The check only runs when a password is set. A
  person whose password holds one of these words keeps it until they change it.
- A home created or renamed afterwards does not call back a password already set.
- An account that signs in through a provider has no password and no check.
- The accounts of the [demo](demo.md) are made by the reset, in code, and are not checked.
- The invitation pages know the invited address only: a person who is invited has no name and
  no home yet.
- It does not check a breached password corpus (ASVS V6.2.12 stays partial).
