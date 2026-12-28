## 2026-12-27: The page offers the people a reminder may go to, and never an id (#1523)

**What was wrong.** The form New reminder existed and could not be used: the service had no list of the people. Its operation took the app and the person's id, and an error repeated that id.

**Decided.**

- The page asks for the people the project lists who may get a reminder. Each one is a reference, the app with a number, and the profile.
- The reference is made with a key drawn at each start of the service and kept nowhere. It works for one project and until the service stops.
- The press reads the configuration again. A person removed in between gets nothing, and the page asks for the choice again.
- One press is out at a time. With no answer in 60 seconds the page says the reminder may have been set, keeps the text and sends nothing again.
- The page's sentences for nobody name no file and no terminal; the contract and the interface's README say where people are added.
- The terminal keeps the app and the id. A messaging app still cannot name another person.

**Rejected.** The number alone as the reference: when a person is removed, the number names the next one, and the reminder would go to somebody else. A hash with no key: a short id can be guessed from it.
