## 2026-12-23: a card whose stored words are not today's is hidden whole from who may not read all of it (CARD-TEXT-MISMATCH)

**Found.** By the review of SENTENCES-5. A card of an effect is stored with its English body. When an update changes the words of a card line, the body of a card that was already open no longer equals today's lines. No line could then be cut out of it, and the messaging card showed the whole stored body, private lines included, to a sender without the permission to read them, with the approval button.

**Decision (the supervisor's).** Fail closed. When the stored body is not the card's lines in today's words and the card has a line this reader may not see, the card says only `CARD_HIDDEN_NOTE_WHOLE` and offers no approval. A reader who may see every line gets the stored text as it is. No new sentence.
