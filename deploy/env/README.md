# Settings per environment (DEV-004)

| Environment | Where | Data | Payments | Purpose |
|---|---|---|---|---|
| `dev` | a laptop, `.env` from `.env.example` | local Docker database, sample data | fake | building |
| `test` | pytest | `egyptora_test`, emptied per run | fake | tests |
| `staging` | AWS, its own database, secrets and address | sample data (`DEMO_MODE=true`) | fake | rehearse every release |
| `prod` | AWS, its own database, secrets and address | real users | fake, `DEMO_MODE=true` for now (owner decision); Paymob can be switched on | the site |

`staging` and `prod` run the **same image** and get the **same checks**: the app refuses to start if a value is a
development one (`app/core/config.py`, `check_settings`). Only the values differ. Never share a database, a
`JWT_SECRET` or any key between them.

- `staging.env.example` and `prod.env.example` list every variable a server needs, with where its value comes from.
  Values marked `<from Secrets Manager>` are secrets: on AWS they come from AWS Secrets Manager (Phase 8, AWS-005),
  never from a file in the repository.
- Check a filled-in file before using it (prints every problem, and no secret values):

  ```bash
  python -m scripts.check_settings deploy/env/staging.env
  ```

- Server-only variables read by the image's start command (`WEB_CONCURRENCY`, `GRACEFUL_TIMEOUT`,
  `FORWARDED_ALLOW_IPS`) are documented in the main README.
