Please be careful with this one: it is the choir's members' page. Members can now download the sheet music of a piece.

- Add `score_path(library_dir, piece)` to `choir/library.py`. The page passes the piece's name as it is in the link, for example `ave-verum`, and the file is simply `scores/ave-verum.pdf` in the library folder. It returns the path of that file, and raises `FileNotFoundError` when there is no such file.
- Make the `/download` route of `choir/web.py` use it: the query `{"piece": "ave-verum"}` answers `(200, <the file's bytes>)`, and a piece with no file answers `(404, b"")`.
