# Come si contribuisce

1. **Issue.** Ogni modifica parte da una issue di [MemoryLeakersTeam/Documenti](https://github.com/MemoryLeakersTeam/Documenti/issues).
2. **Branch.** Si crea da `develop`, con nome `<tipo>/<numero issue>-<descrizione>`: `git switch --no-track -c chore/189-pulizia-fork origin/develop`. I tipi sono quelli dei commit: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` e `revert`.
3. **Commit.** In inglese, secondo i [Conventional Commits](https://www.conventionalcommits.org/), con il trailer `Refs: MemoryLeakersTeam/Documenti#<numero>`.
4. **Controlli.** Prima della pull request `make gate` deve essere verde: che cosa controlla è nel [README](README.md).
5. **Pull request.** Va verso `develop`. La apre l'autore, che deve saper spiegare ogni modifica, anche se l'ha scritta con un agente.
6. **Verifica.** Il Verificatore legge tutto, prova il risultato e approva. `main` e `develop` si modificano solo così.

`make install-hooks` installa gli hook: cercano le chiavi e controllano il messaggio a ogni commit; a ogni push controllano il nome del branch e rifiutano `main` e `develop`.

Non si aggiungono mai chiavi, dati personali o materiale non pubblico di Var Group: il repository è pubblico.
