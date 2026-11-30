# Becky's Anime Club

Becky's Anime Club is a website for our anime club. Members search for anime, vote for next month's club pick, and keep a personal shelf of what they want to watch, are watching, or have finished.

- **Live (through the load balancer):** http://18.170.28.228:8080
- **Demo video:** https://youtu.be/CFh2znpUTDc

## Features

Each member types their name in the "Your name" box. There is no login: the name is what links votes and shelf entries to a person.

- **Search** anime by title using the [Kitsu API](https://kitsu.docs.apiary.io/). Sort by rating, episodes or title, and filter by status and genre. Results show the poster, rating, genres and where to watch.
- **Vote** for next month's club pick. Each name gets one vote per month, and voting again changes it.
- **Shelf:** save an anime with a status (want to watch, watching, finished), an optional 1–5 rating and an opinion. "Show my shelf" lists the entries for your name.
- Votes and shelves are stored in one MySQL database (`schema.sql`) that both web servers share.

### API routes

| Route | What it does |
|---|---|
| `GET /api/search?q=<title>` | Searches Kitsu (optional: `sort`, `status`, `genre`) |
| `POST /api/vote` | Saves a member's vote for next month |
| `GET /api/votes` | Shows the vote tally for next month |
| `POST /api/shelf` | Saves an anime to a member's shelf |
| `GET /api/shelf?member=<name>` | Shows a member's shelf |

## Run it locally

You need Python 3 and MySQL installed.

git clone https://github.com/risaboke/anime-club.git
cd anime-club
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

On Mac or Linux, activate with `source venv/bin/activate` instead.

Create the database and tables:

mysql -u root -p < schema.sql

Copy `.env.example` to a new file called `.env`, and put in your own database details. The `.env` file is listed in `.gitignore`, so passwords never go to GitHub.

Start the app:

python app.py

Then open http://127.0.0.1:5000

## Deployment

### Architecture

`````
            Internet
               |
     Lb01 (HAProxy, 18.170.28.228)
     port 8080, round robin + health checks
          /                    \
 Web01 (10.30.14.42)     Web02 (10.30.19.11)
 Nginx :8080             Nginx :8080
   -> Gunicorn :8000       -> Gunicorn :8000
          \                    /
           shared MySQL database
`````

All traffic between Lb01 and the web servers uses private addresses, which don't change when a server restarts.

### Web servers (done on Web01 and Web02)

1. The app runs under Gunicorn on `127.0.0.1:8000` as the systemd service `anime-club`.
2. Nginx listens on port 8080 and forwards to Gunicorn. It adds an `X-Served-By` header with the server's name, so you can see which server answered.

`/etc/nginx/sites-available/anime-club`:

server {
    listen 8080;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        add_header X-Served-By $hostname always;
    }
}

I enabled it with a link in `sites-enabled`, checked it with `sudo nginx -t`, then ran `sudo systemctl reload nginx`.

On Web01, the firewall allows port 8080 only from Lb01:

sudo ufw allow from 10.30.4.14 to any port 8080 proto tcp

### Load balancer (Lb01)

Lb01 already ran HAProxy for an earlier HTTPS site on ports 80 and 443. I left that setup in place and added a separate frontend and backend on port 8080:

frontend anime-frontend
    bind *:8080
    default_backend anime-backend

backend anime-backend
    balance roundrobin
    option httpchk GET /
    http-check expect status 200
    server web01 10.30.14.42:8080 check
    server web02 10.30.19.11:8080 check

How I applied it safely:

1. Backed up the config with a unique name: `haproxy.cfg.before-anime`
2. Added the new section to the end of the file with `tee -a`
3. Checked it with `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`
4. Applied it with `sudo systemctl reload haproxy`, which keeps existing connections open

### Updating the app

On Web01, then on Web02, one at a time, so the load balancer keeps the site up:

cd ~/anime-club && git pull
sudo systemctl restart anime-club
sudo systemctl is-active anime-club

## Testing and evidence

| Test | Command | Result |
|---|---|---|
| Each server works on its own | `curl -si http://10.30.14.42:8080/api/votes` (and `10.30.19.11`) | `200 OK`, `X-Served-By` web-01 / web-02 |
| Round robin (from Lb01) | 4 × `curl http://127.0.0.1:8080/api/votes` | Alternates between web-01, web-02 |
| Round robin (from the internet) | `curl.exe -s -D - http://18.170.28.228:8080/api/votes` | `200 OK`, alternating servers |
| Shared data | Vote once in the browser, then repeat the requests | The vote appears on both web-01 and web-02 |
| Failover | Stop `anime-club` on Web02, then repeat the requests | All `200 OK` from web-01. Alternates again after restart |

HAProxy sends header names in lowercase (`x-served-by`), so use `grep -i` when you search for the header.

### On the load balancer (Lb01)

The `x-served-by` lines alternate between `7300-web-01` and `7300-web-02`, which shows round robin working. The same screenshot shows the fix to the older HTTPS backend: Web01 now points to its private address, the config is valid, and the HTTPS site returns `200 OK`.

![Round robin on Lb01](Screenshots/lb01-round-robin.png)

### From my laptop, through the load balancer

Before voting, both servers return `"results":[]`. After one vote in the browser, both `web-01` and `web-02` return `Sousou no Frieren` with `"votes":1`. This shows round robin from the internet, and that both servers share one database.

![Round robin and shared vote from my laptop](Screenshots/laptop-shared-vote.png)

## Extra features

### Page design

The page is inspired by a movie-profile layout, with a pink colour scheme (`#E8457A`):

- A dark top bar with a menu (Search, Votes, My shelf) and club social links
- A pink banner, bold section titles, and votes on a pink band
- A footer with the club's links, a quote from the founder, and a menu
- A pink mouse pointer with a glitter trail (laptops only, since phones have no pointer)

All colours are stored once as CSS variables (`--pink`, `--dark`), so the theme can be changed in one place.

![Page design](Screenshots/page-design.png)
![Page Footer design](Screenshots/page-design-footer.png)

### Phone and tablet layout

The page adapts to the screen size:

- **Phone** (600px wide or less): everything stacks in one column at full width, so it's easy to tap.
- **Tablet** (900px wide or less): the anime cards show 2 per row.
- **Laptop:** the normal layout.

How it works:

- A viewport tag makes phones use their real screen width instead of shrinking the page:

<meta name="viewport" content="width=device-width, initial-scale=1">

- Two media queries change the layout on smaller screens:

`````
@media (max-width: 900px) { ... }  /* tablet */
`````
`````
@media (max-width: 600px) { ... }  /* phone */
`````

- Text in boxes is set to 16px, so phones don't have to zoom in when you tap a box.

![Phone view](Screenshots/phone-view.png)

![Tablet view](Screenshots/tablet-view.png)

### Caching Kitsu search results

Each search used to call the Kitsu API. Now the app remembers each search for 10 minutes (`search_anime_cached` in `app.py`):

- If the same title is searched again within 10 minutes, the saved results are returned straight away, without calling Kitsu.
- Searches ignore capital letters, so "Bleach" and "bleach" share one saved result.
- Errors are never saved, so if Kitsu is down for a moment, the next search tries again.
- If more than 100 searches are saved, the cache is emptied, so it can't use too much memory.

![Cache timing](Screenshots/cache-timing.png)

### Clearer error message

If someone tries to vote or save to their shelf without typing a name, the page shows a red `* Type your name at the top first`.

## Security

| Risk | How the app handles it | Where |
|---|---|---|
| SQL injection | Every query uses `%s` placeholders, so user input is never pasted into SQL as code | All database functions in `app.py` |
| Bad input | The server checks every input: name 1–50 characters, rating a whole number 1–5, status from a fixed list, opinion 1000 characters or fewer. Bad input gets a clear `400` error | `add_to_shelf` and `cast_vote` in `app.py` |
| Leaked secrets | The database password is in `.env`, which `.gitignore` keeps out of GitHub. `.env.example` shows the format without real values | `.env`, `.gitignore` |
| API keys | None needed: the Kitsu API is public | none |

## Challenges and how I solved them

- **Port 80 on Lb01 was already taken.** I expected Nginx, but `ss -ltnp` showed HAProxy on ports 80 and 443. I kept HAProxy and added a new port instead of replacing it.
- **An undo command run after a success.** Restoring the backup after validation had passed removed my change twice. Lesson learned: restore only when validation fails, and check the config again after reloading.
- **Header missing from the test output.** `grep X-Served-By` found nothing, because HAProxy lowercases header names. `grep -i` fixed it.
- **Stale address in the old backend.** The earlier HTTPS backend pointed Web01 at an old public address that now belongs to another machine. I changed it to Web01's private address.
- **Cache returned nothing.** My first version had the wrong indentation, so the function ended without a `return`, and Python gave back `None`. Reading the error from the bottom up showed where it broke.

## Known limits

- **No login.** Anyone who types a member's name can see that member's shelf and change their vote. That's fine for a small, friendly club, but it isn't secure.
- Names must be spelled the same way every time.
- Port 8080 uses plain HTTP, so Chrome shows "Not secure".
- Web02 has no host firewall (UFW isn't installed). Only the cloud network's rules protect its port 8080.
- HAProxy logs fail with `/dev/log: No such file or directory`. Traffic is unaffected.
- The health check asks for `/`, so it doesn't notice if the database is down.
- Each web server, and each Gunicorn worker, has its own cache, so the first search of a title may call Kitsu more than once.
- The social links in the header and footer are placeholders until the club's groups exist.

## Credits

- Anime data: [Kitsu API](https://kitsu.docs.apiary.io/)
- Built with [Flask](https://flask.palletsprojects.com/), [PyMySQL](https://pymysql.readthedocs.io/), [Gunicorn](https://gunicorn.org/), [Nginx](https://nginx.org/) and [HAProxy](https://www.haproxy.org/)
