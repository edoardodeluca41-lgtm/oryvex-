# KYVORA CORE

Bot Discord per KYVORA e il catalogo editoriale ORYVEX.

## Funzioni
- `/setup-oryvex`: crea `#oryvex-suggestions` pubblico e `#oryvex-creation` privato. Un amministratore può assegnare un ruolo autorizzato; altrimenti solo il proprietario del server può creare contenuti.
- `/create-oryvex`: registra titolo, trama, genere, autore e formato, genera una copertina ORYVEX e salva la pubblicazione.
- `/suggerisci`: pubblica un'idea nel canale pubblico con reazioni 👍/👎.
- `/catalogo-oryvex`: mostra le ultime pubblicazioni.
- `/statistiche-oryvex`: mostra il totale di pubblicazioni e suggerimenti.

## Installazione
Richiede Python 3.10+.

```bash
python -m pip install -r requirements.txt
python bot.py
```

Crea un'app nel [Discord Developer Portal](https://discord.com/developers/applications), abilita gli scope OAuth2 `bot` e `applications.commands` e concedi solo i permessi necessari: Manage Channels, View Channels, Send Messages, Embed Links, Attach Files, Read Message History e Add Reactions.

Imposta la variabile segreta `DISCORD_TOKEN` nell'ambiente di esecuzione. **Non inserire il token nel repository o in chat.** Se viene esposto, rigeneralo dal Developer Portal.

## Database e hosting
Il database SQLite è locale al processo. Su hosting effimero i dati possono andare persi quando l'istanza viene ricreata: serve un volume persistente o un database gestito per conservarli. GitHub conserva il codice, ma non mantiene il bot online; GitHub Actions non è hosting continuo. Non è garantito un hosting 24/7 gratuito. Non attivare servizi a pagamento senza consenso.

## Stato
Codice iniziale pronto nel repository. Restano da configurare token, invito del bot nel server e hosting.
