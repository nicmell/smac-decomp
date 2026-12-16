# Convenzioni di lavoro

Lo scopo e il diario degli esperimenti sono in ANALISI.md. Il repository pubblico raccoglie appunti di studio. Gli eseguibili originali, gli asset del gioco, i database IDA e i prodotti della traduzione si conservano nella cartella di lavoro locale.

I controlli seguono project-setup. `uv run smac-gate` li esegue tutti e l’hook di pre-commit, attivato da `uv run smac setup`, lo richiama. I comandi sono descritti in README.md. Le modifiche si sviluppano e si committano direttamente su `main`, in piccoli incrementi verificati. Per le dipendenze usare versioni pubblicate da almeno sette giorni. Nei progetti esterni prevalgono le loro convenzioni.

Prima delle compilazioni e delle prove che richiedono molta RAM controllare i processi concorrenti e la memoria disponibile con `memory_pressure -Q`. Sotto il 20% di memoria libera attendere, salvo misure che dimostrino spazio sufficiente. Misurare i run con `/usr/bin/time -l` e registrare tempo reale, RSS massimo e numero di job nel diario.

Per una modifica al codice preparare il piano per revisione. Ogni nuovo test identifica il difetto che riproduce e precede la correzione.
