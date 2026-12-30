# Aasan

A ticket booking platform for high-demand events, built to learn production system design and applied AI.

**Status:** stage 1 of 12 is complete. Next: the seat map and booking.

## Run it

You need Docker, Git and Make. On Windows, run these commands in Ubuntu (WSL2).

```bash
make setup   # once: creates .env and turns on the secret check
make up      # start everything
make seed    # add sample events and accounts
make check   # formatting, types, module boundaries and tests
make down    # stop; data is kept
```

Open Aasan at <http://localhost:3000>. The API description is at <http://localhost:8000/docs>. Run `make help` to see every command.

On Windows, keep an Ubuntu window open while you use Aasan. Windows stops WSL2, and the containers with it, soon after the last window closes.

The first run downloads images, so it takes longer than later runs.

## Sign in

`make seed` adds 40 invented events and an account for each kind of person. The password is `local-only-password`.

| Account | Can do |
| --- | --- |
| `customer@aasan.example` | Browse events |
| `organiser@aasan.example` | Add venues and publish events |
| `admin@aasan.example` | Approve organisers |

Organisers and admins also need a one-time code. `make seed` shows it, and you can run it as often as you like. A code works once, for 30 seconds.

These accounts are public, so the command refuses to run anywhere except the local setup. Keycloak forgets every account on `make down`, and `make seed` brings these three back.

You can also choose **Sign in** and then **Register** to make an account of your own.

Keycloak's own admin pages are at <http://localhost:8080>. The local user name is `admin` and the password is `local-only-password`.

## Publish an event

The sample organiser can publish right away: open **Your events > New event**.

To go through the whole story, register a new account and open **your name > Become an organiser**. Then approve it as `admin@aasan.example` in a private window, because nobody can approve their own application. The new organiser is signed out, and sets up a one-time code with an authenticator app at the next sign-in.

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

## Go through the whole site

`make e2e` opens the running site in a real browser and does what people do: sign in with a code, apply, approve, publish and cancel. It needs `make up` first, and cancels the events that it creates. After a failure, `tests/e2e/results` holds a recording of every step.

## See the components

`make storybook` shows every component in all its states at <http://localhost:6006>. The same pages are tests: `make check` opens each one in a real browser and looks for accessibility problems.

## Change the API

The web app talks to the API through a TypeScript client, which is generated from the API's own description. After changing a route, run `make contracts` and commit the result. `make check` fails if you forget.

## Read more

- [Design document](docs/design.md)
- [Lesson 1: Foundations](docs/lessons/01-foundations.md), with four ways to break it
- [Decisions](docs/decisions), and the options we did not choose
- [Stage 1 plan: Foundations](docs/plans/stage-01-foundations.md)
