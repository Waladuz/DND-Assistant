# Bereinigter VTT-Spielstand

`vtt-gameplay.sql` enthält die Spielstände der Kampagne **Legacy TEST** aus der lokalen Web-Datenbank auf Alembic-Revision `0005`. Enthalten sind Charakterwerte und Ressourcen, Inventar, Gegenstände, Zauber und Zauberplätze, Monster mit Aktionen sowie Begegnungen und ihre Beteiligten.

Konten, Zugriffsfreigaben, Sitzungen, Einladungen, Historien, private Notizen, Karten, Bilddateien und Legacy-Rohdaten gehören zum lokalen Betriebsstand. Für eine vollständige Sicherung der eigenen Umgebung steht das PostgreSQL-Backup-Verfahren zur Verfügung. [Tests und Wiederherstellung](../docs/DEVELOPMENT_SETUP.md#tests-und-wiederherstellung)

## Spielstand einspielen

Lege eine separate leere PostgreSQL-Datenbank an. Das Beispiel verwendet `vtt_restored` mit der portablen lokalen Installation. Ersetze `DB_USER` und `URL_ENCODED_PASSWORD` durch die Zugangsdaten der Zielumgebung. `psql` fragt das Passwort interaktiv ab.

```powershell
$env:VTT_DATABASE_URL = 'postgresql+psycopg://DB_USER:URL_ENCODED_PASSWORD@127.0.0.1:55439/vtt_restored'
.\.venv-vtt\Scripts\python.exe -B -m alembic upgrade 0005
.\.vtt-local\pgsql\bin\psql.exe -X -W -h 127.0.0.1 -p 55439 -U DB_USER -d vtt_restored -v ON_ERROR_STOP=1 -f .\data\vtt-gameplay.sql
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt bootstrap-admin spielleitung --display-name "Spielleitung" --campaign legacy-test
.\.venv-vtt\Scripts\python.exe -B -m vtt
```

Bei einem neueren Code-Stand migriere das Schema vor dem Start mit `alembic upgrade head` weiter. Melde dich anschließend mit dem neu angelegten Betriebskonto an und richte bei Bedarf Einladungen und Charakterfreigaben ein. [Kurzanleitung](../docs/QUICKSTART.md)
