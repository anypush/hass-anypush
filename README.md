# anypush for Home Assistant

Send Home Assistant messages to an [anypush](https://anypush.app) channel.

If you only want notifications on your own phone, Home Assistant's companion app already does
that. Use this integration for what comes with a channel: an alert when Home Assistant stops
sending its heartbeat (you set up the automation), sharing a channel with people who have no Home
Assistant account, and one inbox with your other scripts and AI agents.

anypush is an app for Android (7 and up, on [Google Play](https://play.google.com/store/apps/details?id=app.anypush))
and iPhone ([App Store](https://apps.apple.com/app/id6843514777)). In the app you make a channel
and copy its address; this integration sends messages to that address. anypush is free to start
and has no ads.

## What it does

- Every anypush channel you add becomes a notify entity, for example `notify.front_door`. It works
  with the standard `notify.send_message` action (message and title).
- The `anypush.send` action also sets the priority (low, normal or high), a link that opens when
  the notification is tapped, a ring (for what cannot wait) and a picture.
- The `anypush.ask` action sends a question with answers to tap, a typed reply, or both. With a
  wait it returns the answer to your automation, so Home Assistant can act on what you decided
  from your phone.
- The `anypush.heartbeat` action reports the exit status of a job. Status `0` is a silent
  heartbeat: no notification, and it restarts the channel's "tell me when this goes quiet" clock.
  Status `1` to `255` sends a high-priority alert "Exited with status N", at most once an hour per
  status.

Messages go out over HTTPS when an action runs. The integration does not poll, and setup sends
nothing to your phone.

## Requirements

- Home Assistant 2026.10 or later (tested with 2026.10.4).
- The anypush app on an Android phone or iPhone, and the address of a channel made in it.

## Install

### Home Assistant 2026.11 and later: the Marketplace

From Home Assistant 2026.11, HACS is built in as the Marketplace. Adding a custom repository needs
a GitHub connection; the Marketplace asks for it when needed.

1. Go to **Settings** > **Marketplace**.
2. In the upper-right corner, select **Add from link**.
3. Under **GitHub link**, enter `anypush/hass-anypush` and select **Add**. If the Marketplace asks
   for the **Type**, choose integration and select **Add** again.
4. Open the repository page, select **Install**, check the version and select **Install** again.
5. If a repair under **Settings** > **System** > **Repairs** asks for a restart, restart Home
   Assistant.

### Home Assistant 2026.10 with HACS

1. In HACS, open the three-dot menu in the top right corner and select **Custom repositories**.
2. Add `https://github.com/anypush/hass-anypush`, select the type **Integration** and select
   **Add**.
3. Open anypush in HACS, download it and restart Home Assistant.

### Manual

Copy `custom_components/anypush` into the `custom_components` folder of your Home Assistant
configuration and restart Home Assistant.

## Set up

1. In the anypush app, open the channel and copy its address. It looks like
   `https://anypush.app/h/YOUR_CHANNEL_TOKEN`.
2. In Home Assistant, go to **Settings** > **Devices & services** > **Add integration** and choose
   **anypush**.
3. Enter a name and paste the address (the token at its end alone also works). The name becomes
   the entity: "Front door" gives `notify.front_door`.

Add the integration once per channel; a channel can be added only once. Setup checks the shape of
the address only and sends nothing.

The address is a secret: anyone who has it can send to your phone. The integration keeps it in the
config entry only, masks it in the setup form, and never writes it to the log or into an error
message. The entity and device IDs come from a hash of the address, not from the address itself.

## Actions

### `notify.send_message`

| Field     | Required | Notes                  |
| --------- | -------- | ---------------------- |
| `message` | yes      | 1 to 4096 characters   |
| `title`   | no       | at most 256 characters |

### `anypush.send`

Target: one or more anypush notify entities.

| Field      | Required | Notes                                                       |
| ---------- | -------- | ----------------------------------------------------------- |
| `message`  | yes      | 1 to 4096 characters                                        |
| `title`    | no       | at most 256 characters                                      |
| `priority` | no       | `low`, `normal` or `high`; without it, anypush uses normal  |
| `url`      | no       | an http or https link, opened when the notification is tapped |
| `ring`     | no       | `true`: the phone rings, where the channel allows it; otherwise the message arrives without ringing |
| `image`    | no       | the https address of a PNG, JPEG or WebP picture of at most 5 MB, shown with the message |

### `anypush.ask`

Target: one or more anypush notify entities. Returns a response when called with a response variable.

| Field      | Required | Notes                                                              |
| ---------- | -------- | ------------------------------------------------------------------ |
| `message`  | yes      | the question, 1 to 4096 characters                                 |
| `title`    | no       | at most 256 characters                                             |
| `choices`  | no*      | 2 to 8 answers to tap, each up to 32 characters                    |
| `reply`    | no*      | `true`: the person may type an answer, alone or beside the choices |
| `default`  | no       | one of the choices: the answer when the wait runs out or the question expires and nobody answered; choose the safe one |
| `expires`  | no       | how long the question stays open, such as `30m` or `2h`; default 24 hours, at most 7 days |
| `wait`     | no       | seconds to wait for the answer, `0` to `900`; with `0` the action returns at once |
| `ring`     | no       | as in `anypush.send`                                               |
| `image`    | no       | as in `anypush.send`                                               |

\* A question needs `choices`, `reply: true`, or both.

The response has `answer` (what the person tapped or typed), `timed_out` (`true` when the wait ran
out), `answered_via` (`app` or `notification` for a person, `default` for a timer), `status` and `id`.
When the wait runs out the question closes with its `default` as the answer and `answered_via` is
`default`; with no default `answer` is empty and the question stays open on the phone. A typed reply
is free text from a person: compare it, and do not put it into a shell command or a template that
runs code.

### `anypush.heartbeat`

| Field             | Required | Notes                                     |
| ----------------- | -------- | ----------------------------------------- |
| `config_entry_id` | yes      | the channel                               |
| `status`          | no       | `0` to `255`, as a shell prints it; default `0` |

In the action editor, pick the channel from the list. To see its `config_entry_id` for YAML, switch
the editor to YAML mode after picking it. A check-in channel does not take exit statuses.

## Examples

### Ask before opening the garage door

The automation waits for your answer on your phone, up to two minutes, and acts on it. If nobody
answers, nothing happens.

```yaml
automation:
  - alias: "Garage door request"
    triggers:
      - trigger: state
        entity_id: binary_sensor.car_at_gate
        to: "on"
    actions:
      - action: anypush.ask
        target:
          entity_id: notify.front_door
        data:
          message: "Your car is at the gate. Open the garage door?"
          choices: ["Open", "Leave it"]
          wait: 120
        response_variable: reply
      - if: "{{ reply['notify.front_door'].answer == 'Open' }}"
        then:
          - action: cover.open_cover
            target:
              entity_id: cover.garage_door
```

### Tell me when the front door opens

```yaml
automation:
  - alias: "Front door opened"
    triggers:
      - trigger: state
        entity_id: binary_sensor.front_door
        to: "on"
    actions:
      - action: notify.send_message
        target:
          entity_id: notify.front_door
        data:
          title: "Front door"
          message: "The front door opened at {{ now().strftime('%H:%M') }}."
```

### High-priority alert when a backup fails

Home Assistant's backup integration has the event entity `event.backup_automatic_backup`.

```yaml
automation:
  - alias: "Backup failed"
    triggers:
      - trigger: state
        entity_id: event.backup_automatic_backup
        not_from:
          - "unavailable"
          - "unknown"
    conditions:
      - condition: state
        entity_id: event.backup_automatic_backup
        attribute: event_type
        state: "failed"
    actions:
      - action: anypush.send
        target:
          entity_id: notify.backups
        data:
          title: "Home Assistant backup"
          message: >-
            The automatic backup failed:
            {{ state_attr('event.backup_automatic_backup', 'failed_reason') }}
          priority: high
          url: "https://my.home-assistant.io/redirect/backup/"
```

### A nightly heartbeat

Status `0` sends no notification; it restarts the channel's "tell me when this goes quiet" clock.
If Home Assistant stops sending it, the channel goes quiet.

```yaml
automation:
  - alias: "Nightly anypush heartbeat"
    triggers:
      - trigger: time
        at: "03:00:00"
    actions:
      - action: anypush.heartbeat
        data:
          config_entry_id: YOUR_CONFIG_ENTRY_ID
          status: 0
```

## Errors

An action that anypush refuses fails with a clear error (and the automation step fails). Nothing
is retried automatically.

| anypush answer     | Error                                                                    |
| ------------------ | ------------------------------------------------------------------------ |
| 404                | No channel at this address: deleted in the app, or the address is wrong. Delete the entry and add the channel again. |
| 409                | A check-in channel does not take this request.                           |
| 413                | The request is larger than 64 KiB.                                       |
| 422                | A field is wrong; the error shows anypush's explanation.                 |
| 429                | Rate limit: 60 messages a minute per channel, or the app's daily cap. Shows when to try again. |
| 503                | anypush is briefly unavailable. Shows when to try again.                 |
| timeout or network | anypush could not be reached within 10 seconds.                          |

## Development

Tests use `pytest-homeassistant-custom-component` 0.13.375 (Home Assistant 2026.10.4), which needs
Python 3.14.2 or later.

```sh
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements_test.txt
.venv/bin/python -m pytest
```

## Links

- anypush: https://anypush.app
- Sending from scripts: https://anypush.app/webhooks

## License

MIT, see [LICENSE](LICENSE).
