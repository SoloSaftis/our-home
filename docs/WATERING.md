# Watering with a time limit

Our Home never starts water unless something in Home Assistant itself will stop it. Tried with a real Home Assistant and an invented valve: with Our Home stopped while the water ran, the valve closed after one minute. Not tried with a real valve.

Use a dedicated water switch that reports its actual state. Fit a valve that shuts when power is lost. Keep a hand tap within reach. A switch reading cannot tell you whether water is flowing. Do not use a door relay, a switch group, a pump shared with another zone or a switch also listed as a light.

Make and download a Home Assistant backup first. Keep changes off in Our Home while setting up. Use the actual entity names from Home Assistant in place of the examples. Leave out the limit to keep a zone look only.

## One zone

Put these fields at the top level of the home file, alongside the floors. Use an existing room id. Each zone needs its own switch, safety automation and, for the script method, its own script. Use whole minutes from 1 to 60. Start with one minute.

```json
{
  "watering_one": true,
  "watering": [
    {
      "id": "roses", "name": "Roses", "room": "garden",
      "valve": "switch.roses", "moisture": "sensor.roses_soil",
      "minutes": 1, "limit": "script", "script": "script.water_roses",
      "automation": "automation.roses_safety_stop"
    }
  ]
}
```

By default every other zone must report closed. Set `watering_one` to false only for independent supplies. This check covers starts through this copy of Our Home. Disable competing schedules and controls. A zone started elsewhere can still run at the same time.

## Home Assistant

These examples use the usual includes in configuration.yaml. Keep existing entries. Do not repeat a key. Check the configuration before restarting. Verify the resulting entity names under Developer tools, States. Home Assistant can add a suffix.

```yaml
script: !include scripts.yaml
automation: !include automations.yaml
```

Add this to scripts.yaml for an ordinary switch. The target is fixed. The script checks the safety stop again and rejects times over one minute in this example. An early Stop ends the wait once the switch reports off.

```yaml
water_roses:
  alias: Water roses
  mode: single
  fields:
    minutes:
      name: Minutes
      required: true
      selector:
        number:
          min: 1
          max: 1
          step: 1
  sequence:
    - condition: template
      value_template: "{{ minutes is integer and 1 <= minutes <= 1 }}"
    - condition: state
      entity_id: automation.roses_safety_stop
      state: "on"
    - condition: state
      entity_id: switch.roses
      state: "off"
    - action: switch.turn_on
      target:
        entity_id: switch.roses
    - wait_for_trigger:
        - trigger: state
          entity_id: switch.roses
          to: "off"
      timeout:
        minutes: "{{ minutes | int }}"
      continue_on_timeout: true
    - action: switch.turn_off
      target:
        entity_id: switch.roses
```

Add this separate entry to automations.yaml **for either method**. It closes on startup and after one minute open. The periodic check retries a missed stop and covers a reload while open. Leave it enabled. A timer expiry event alone can be missed while Home Assistant is down.

```yaml
- id: roses_safety_stop
  alias: Roses safety stop
  initial_state: true
  mode: single
  triggers:
    - trigger: homeassistant
      event: start
      id: boot
    - trigger: state
      entity_id: switch.roses
      to: "on"
      for:
        minutes: 1
      id: overdue
    - trigger: time_pattern
      seconds: "/15"
      id: retry
  conditions:
    - condition: or
      conditions:
        - condition: trigger
          id: boot
        - condition: state
          entity_id: switch.roses
          state: "on"
          for:
            minutes: 1
  actions:
    - action: switch.turn_off
      target:
        entity_id: switch.roses
```

For a longer run change the home file minutes, the script selector maximum and template upper bound, and both one-minute limits in the automation together. Test again. Keep the switch and automation names consistent everywhere. Our Home checks that the named automation reports on. It cannot check what the automation or script actually does.

## Device timer instead

For a RainMachine **zone switch**, keep the automation above with the actual zone switch name. Omit the script and its field. Use this zone in the list.

```json
{
  "id": "roses", "name": "Roses", "room": "garden",
  "valve": "switch.roses", "moisture": "sensor.roses_soil",
  "minutes": 1, "limit": "rainmachine",
  "automation": "automation.roses_safety_stop"
}
```

Our Home sends the equivalent of this Home Assistant action. The controller receives seconds. Check that the controller shows a countdown and starts immediately. Do not use a programme switch or a controller that queues the request for later.

```yaml
action: rainmachine.start_zone
target:
  entity_id: switch.roses
data:
  zone_run_time: 60
```

Stop sends this for either method, even if the safety stop is off or the weather has changed.

```yaml
action: switch.turn_off
target:
  entity_id: switch.roses
```

## Try with a bucket

1. Disconnect the watering line. Lead the outlet into a bucket by a drain. Use a trickle and a bucket large enough for the test. Stay by the hand tap with a watch. Shut it at once if the bucket might overflow or a stop fails.
2. With the tap shut and the outlet safe, check the switch and automation names. In Home Assistant turn the switch on by itself. Check that the automation turns it off after one minute. Also check a Home Assistant restart with the tap shut. Confirm that the valve closes. Check the automation trace.
3. Run `python3 -m ourhome check my/home.json` and `python3 -m ourhome compare`. Resolve missing or silent devices. Check the valve reading against Home Assistant in look-only mode. Check the script, automation and times by hand: the file check sees only that the names are there and well formed, not what they do.
4. Only when ready, enable `allow.change` and restart Our Home. This enables other changes too. Use an account with the garden right and the room. In dry, frost-free conditions open the tap a little. On Outside press Start. Check the right outlet, the open reading and planned end. Press Stop. Check the flow stops and the switch reports off.
5. Repeat and stop the Our Home process after water starts. Leave Home Assistant running. Check that flow stops at one minute. For RainMachine also test the controller with its network disconnected after the countdown starts. If anything fails, shut the tap, leave changes off and investigate before use.

The planned end is measured from the request. A delayed or accepted request does not prove that a valve moved. The open time comes from Home Assistant's last state change. It can be lost on restart. Our Home forgets plans on restart. A missing weather reading does not block watering. Check local conditions yourself. A power cut, lost connection, failed relay, stuck valve or wrong configuration can defeat a stop. Use an independent physical cut-off wherever escaping water could cause damage.

## Trying the script with invented devices

In an isolated Willow test installation use the existing `switch.demo_water_front` in place of `switch.roses` throughout the YAML. If there are no includes yet, create the two files and add the includes above. In a copy of Willow's home file keep the first zone's own name, id, room, valve and moisture sensor. Set its minutes to 1 and add the script limit, script and automation fields from the first example. Leave the other zones look only. Use the real Home Assistant script and automation engines for this check. A pretend automation that merely reports on would give false reassurance.
