## 2026-12-26: text typed and not sent comes back while the page is open (KEEP-TYPED; #1494)

**The decision.** What a person typed and did not send or save comes back at its place while the page is open: after the panel closed, the project changed, the token was asked again or the width crossed to the phone layout. It is kept in the page's memory only, by project, place and agent or source (`interface/js/app/unsent.js`). The places: the chat message and a refused line, the profile, a memory in edit, the instructions, a source's description and the New routine form.

**The hash stays with the text.** A profile, a memory and the instructions are saved over the hash they were typed over, also after they came back. Over a text changed meanwhile the page shows both; Save is refused by the service as before, and "Save mine instead" sends the hash of the version drawn. A source's description has no hash in the service, so the page compares the text the person began from and sends nothing over another one until "Save mine instead".

**A refusal nobody saw** is said once in the toasts stack, naming the text and the project, with Open and Dismiss. The service's sentence stays at the place. A 401 is no refusal: the text stays and nothing is said.

**Rejected.** Keeping it in `sessionStorage` or `localStorage`: it would outlive "Forget the token" and leave a project's words on the device. One map in each block: a block is made again at every close. Sending a late refusal's sentence in the notice: it can name a hash and says nothing without its place.

**Left out, and why.** The team channel's message: the field is not drawn on the service. New reminder: the service has no route for its recipients, so the form is not offered. New source: its fields exist only for a file already chosen, and files are never kept. The caption review: a module kept as it was, not named by the issue. The token, the pairing code and the phone's name are never kept; the decision card keeps its own store (W2-171).
