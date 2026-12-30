# Aasan

A ticket booking platform for high-demand events, built to learn production system design and applied AI.

**Status:** stage 1 of 12, task 10 of 11.

## Run it

You need Docker, Git and Make. On Windows, run these commands in Ubuntu (WSL2).

```bash
make setup   # once: creates .env and turns on the secret check
make up      # start everything
make check   # formatting, types, module boundaries and tests
make down    # stop; data is kept
```

Open Aasan at <http://localhost:3000>. The API description is at <http://localhost:8000/docs>. Run `make help` to see every command.

On Windows, keep an Ubuntu window open while you use Aasan. Windows stops WSL2, and the containers with it, soon after the last window closes.

The first run downloads images, so it takes longer than later runs.

## Sign in

1. Open <http://localhost:3000>, choose **Sign in** and then **Register**. Use a made-up email address and a password of at least 12 characters.
2. You come back to Aasan, signed in. In the browser's developer tools, under **Application > Cookies**, look for `aasan_session`.
3. Open <http://localhost:3000/api/v1/me> to see who is signed in.
4. See the session itself, which never leaves the server:

```bash
docker compose -p aasan exec redis sh -c 'redis-cli --scan --pattern "session:*"'
```

Keycloak's own admin pages are at <http://localhost:8080>. The local user name is `admin` and the password is `local-only-password`. Accounts are lost on `make down`.

## Make yourself an admin

Admins approve organisers. Register first, then run this in Ubuntu with your own email address:

```bash
docker compose -p aasan exec keycloak bash -c '
  cd /opt/keycloak/bin
  ./kcadm.sh config credentials --server http://localhost:8080 --realm master --user admin --password local-only-password
  ./kcadm.sh add-roles -r aasan --uusername you@example.com --rolename admin'
```

Sign in again. Keycloak now asks you to set up a one-time code with an authenticator app on your phone.

## Publish an event

You need two accounts, because nobody can approve their own application. Use a private window for the second one.

1. As the first person, open **your name > Become an organiser** and apply.
2. As an admin, open **Applications** and approve it. The first person is signed out.
3. As the first person, sign in again and set up the one-time code. Open **Your events**, add a venue, create an event and publish it.

To see a form survive the end of a session, fill in a new event, run the command below, and then save. It signs everybody out.

```bash
docker compose -p aasan exec redis redis-cli flushdb
```

After a change to `infra/keycloak`, run `make down` and then `make up`, because Keycloak reads that file only when it starts empty.

## Follow one request

Every response has an `X-Request-ID` header, and every log line about that request carries the same ID. In Ubuntu:

```bash
curl -i http://localhost:8000/nowhere
docker compose -p aasan logs api | grep PASTE-THE-ID-HERE
```

## Add sample events

With Aasan running, `docker compose -p aasan exec api python -m aasan.seed` adds 40 invented events. It refuses to run anywhere except the local setup, and running it twice changes nothing.

## See the components

`make storybook` shows every component in all its states at <http://localhost:6006>. The same pages are tests: `make check` opens each one in a real browser and looks for accessibility problems.

## Change the API

The web app talks to the API through a TypeScript client, which is generated from the API's own description. After changing a route, run `make contracts` and commit the result. `make check` fails if you forget.

## Read more

- [Design document](docs/design.md)
- [Stage 1 plan: Foundations](docs/plans/stage-01-foundations.md)
