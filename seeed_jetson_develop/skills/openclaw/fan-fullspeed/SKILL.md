---
name: fan-fullspeed
description: Drive the Jetson PWM fan to 100% for sustained high-load work, and report the actual PWM value read back from the device tree node.
---

# Run the Fan at Full Speed

Benchmarks and long inference runs throttle without airflow; some carrier boards ship with a conservative fan curve.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Set the fan and read it back

```bash
sudo sh -c 'echo 255 > /sys/devices/pwm-fan/target_pwm' 2>/dev/null || sudo jetson_clocks --fan
cat /sys/devices/pwm-fan/target_pwm 2>/dev/null || echo '[i] pwm-fan node not present on this board'
```

Expected: the read-back value is `255`.

## Verify

```bash
[ "$(cat /sys/devices/pwm-fan/target_pwm 2>/dev/null)" = "255" ] && echo '[OK] fan 100%' || echo '[FAIL] pwm not 255'
```

Expected: `target_pwm` reads back as `255`.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `pwm-fan` node missing | Different board / no PWM fan header | `ls /sys/class/hwmon/*/pwm*`; control via hwmon instead |
| Fan loud but temperatures still high | Airflow, not fan speed | Check heatsink seating and ambient temperature |
| Resets after reboot | Not persisted | Expected — re-apply, or add a systemd oneshot unit |
