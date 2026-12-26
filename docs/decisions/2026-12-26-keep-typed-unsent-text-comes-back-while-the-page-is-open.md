## 2026-12-26: text typed and not sent comes back while the page is open (KEEP-TYPED; #1494)

**The decision.** What a person typed and did not send or save comes back at its place while the page is open: after the panel closed, the project changed, the token was asked again or the width crossed to the phone layout. It is kept in the page's memory only, by project, place and agent or source (`interface/js/app/unsent.js`). The places: the chat message and a refused line, the profile, a memory in edit, the instructions, a source's description and the New routine form.

**The hash stays with the text.** A profile, a memory and the instructions are saved over the hash they were typed over, also after they came back. Over a text changed meanwhile the page shows both; Save is refused by the service as before, and "Save mine instead" sends the hash of the version drawn. A source's description has no hash in the service, so the page compares the text the person began from and sends nothing over another one until "Save mine instead".

**Between a Save and its read**, the text just written stands for the saved one, so it is neither "Not saved yet." nor a change by someone else, and what is typed on is built on it. A text that is read as saved is kept no longer, nor is its refusal: the save worked and only its answer was lost. A Save of the unchanged text that is refused wrote nothing, so its refusal stays. A text discarded while its save was out does not come back with a refusal.

**A send with no answer** after 60 seconds is given up: the text stays in the field, unsent, and the person may send again. **A new routine** created while its form was away is said there when the form is shown again.

**Limits.** The drawer sends one write at a time: a press while another is out changes nothing. A source's description carries no hash, so a change made between its last read and the Save is written over. A send given up after 60 seconds may still have reached the service, and sending again then stores the line twice. A Save pressed between a Save and its read is refused, since the page does not have the new hash yet.

**A refusal nobody saw** is said once in the toasts stack, naming the text and the project, with Open and Dismiss. The service's sentence stays at the place. A 401 is no refusal: the text stays and nothing is said.

**Rejected.** Keeping it in `sessionStorage` or `localStorage`: it would outlive "Forget the token" and leave a project's words on the device. One map in each block: a block is made again at every close. Sending a late refusal's sentence in the notice: it can name a hash and says nothing without its place.

**Left out, and why.** The team channel's message: the field is not drawn on the service. New reminder: the service has no route for its recipients, so the form is not offered. New source: its fields exist only for a file already chosen, and files are never kept. The caption review: a module kept as it was, not named by the issue. The token, the pairing code and the phone's name are never kept; the decision card keeps its own store (W2-171).
