# Come si contribuisce

1. **Issue.** Ogni modifica parte da una issue di [MemoryLeakersTeam/Documenti](https://github.com/MemoryLeakersTeam/Documenti/issues).
2. **Branch.** Si crea da `develop`, con nome `<tipo>/<numero issue>-<descrizione>`: `git switch --no-track -c chore/189-pulizia-fork origin/develop`. I tipi accettati dall'hook sono `feature`, `bugfix`, `hotfix`, `release` e `chore`.
3. **Commit.** In inglese, secondo i [Conventional Commits](https://www.conventionalcommits.org/), con il trailer `Refs: MemoryLeakersTeam/Documenti#<numero>`.
4. **Controlli.** Prima del push si eseguono i test e i controlli elencati nel [README](README.md).
5. **Pull request.** Va verso `develop`. La apre l'autore, che deve saper spiegare ogni modifica, anche se l'ha scritta con un agente.
6. **Verifica.** Il Verificatore legge tutto, prova il risultato e approva. `main` e `develop` si modificano solo così.

`make install-hooks` installa gli hook che controllano i messaggi di commit e i nomi dei branch.

Non si aggiungono mai chiavi, dati personali o materiale non pubblico di Var Group: il repository è pubblico.
