# Home Network Doctor (monitor)

A small program you leave running on any computer at home (Windows, Mac or Linux,
Python 3.8+, nothing to install). It checks your network every 30 seconds and the
Home Fix site shows the result: **"Everything looks good"** or exactly what's wrong
and how to fix it.

```
python3 home_monitor.py            # Windows: py home_monitor.py  (pyw to run with no window)
```

Then open http://localhost:8765 on that computer. To open it on phones and laptops on
your Wi-Fi too, start it with `--phones` and use the address it prints (like
`http://192.168.1.23:8765`). Anyone on your Wi-Fi can then see the page, so use it only
on a network you trust.

## What it checks, in order

| # | Check | Broken here means |
|---|-------|-------------------|
| 1 | This computer has an address and knows the router | Its Wi-Fi/cable is off, or the router stopped handing out connections |
| 2 | Wi-Fi signal (Windows/Linux) | Weak signal in this spot |
| 3 | Router answers | Router is off or frozen |
| 4 | Internet (1.1.1.1 and 8.8.8.8) answers | Modem, line or provider is down |
| 5 | DNS turns names into addresses | DNS problem |
| 6 | A test page loads normally | Sign-in page, filter, VPN in the way |
| 7 | Each device in `netdoctor.json` answers | That device is offline |

The first broken link explains the rest, so a dead router isn't also reported as
"internet down" and "every device offline".

## Name your devices

Copy `netdoctor.example.json` to `netdoctor.json` and put in your devices' addresses
(find them in your router's app under "connected devices"). Types: `mesh`, `printer`,
`camera`, `smart`, `tv`, `computer`, `phone`, `other`.

## The AI agent box

The site's "AI agent training about errors and fixes" box shows Fixer, a home-made AI that
studies real fixes in a loop (a separate program, `scripts/fixer_study.py` in llm-from-scratch).
To show it, add the file where it writes its progress to `netdoctor.json`, next to `"devices"`:

```json
"agent_status": "C:/path/to/llm-from-scratch/models/fixer_study/status.json"
```

The monitor only reads that file and serves it at `/api/agent`.

## Options

```
--once                 run one check, print a report, exit
--simulate router-down show a pretend problem (also: ok, internet-down, dns,
                       unstable, device-offline, weak-wifi)
--phones               let phones and laptops on your Wi-Fi open the page
--interval 30          seconds between checks
--port 8765            web page port
```

Problems and when they cleared are saved to `netdoctor-history.jsonl`, handy when
your provider asks "when did it go out?".
