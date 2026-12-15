# Convenzioni di lavoro

Lo scopo e il diario degli esperimenti sono in ANALISI.md. Il repository pubblico raccoglie appunti di studio. Gli eseguibili originali, gli asset del gioco, i database IDA e i prodotti della traduzione si conservano nella cartella di lavoro locale.

Prima della prima feature impostare i controlli del linguaggio secondo project-setup. Fino ad allora il controllo dei documenti è `git diff --cached --check`. Nuove feature su un branch dedicato. Per le dipendenze usare versioni pubblicate da almeno sette giorni. Nei progetti esterni prevalgono le loro convenzioni.

Prima delle compilazioni e delle prove che richiedono molta RAM controllare i processi concorrenti e la memoria disponibile con `memory_pressure -Q`. Sotto il 20% di memoria libera attendere, salvo misure che dimostrino spazio sufficiente. Misurare i run con `/usr/bin/time -l` e registrare tempo reale, RSS massimo e numero di job nel diario.

Per una modifica al codice preparare il piano per revisione. Ogni nuovo test identifica il difetto che riproduce e precede la correzione.
