# LeLight Home Assistant integration

Based on [v1ack/smartLightConnector](https://github.com/v1ack/smartLightConnector)

There are at least 3 apps with the same light control

|         **Icon**          |         **Name**          |     **package**      |
|:-------------------------:|:-------------------------:|:--------------------:|
| ![](.github/gm_light.jpg) |      GM Smart Light       |   com.hm.simpleble   |
| ![](.github/lelight.jpg)  |      Le Smart Light       | cn.lelight.smart.lzg |
|   ![](.github/le+.jpg)    | Le+ Pro (simple ble mode) |   com.lelight.pro    |

If your lamp works with any of the above apps, this integration is for you

LeLight sends commands using BLE advertisements. Home Assistant needs access to
the system D-Bus on a Linux host with BlueZ and a powered Bluetooth adapter that
supports BLE advertising. For Home Assistant Container, mount the host's D-Bus
socket. LeLight uses the local adapter for transmission.

The lamp does not report its state. Home Assistant shows the last successfully
sent state and initially shows the lamp as off after a restart.

## Configuration

1. Connect your lamp to any of the above apps
2. Find `Current ID (mode)` in app settings
3. Install this integration and restart Home Assistant
4. Find `LeLight` in Home Assistant integration list
5. Enter the eight-character hexadecimal ID from step 2 in the `ID` field.
6. Enter the lamp's group ID (0–255). Leave it at `0` for the default group.
   To configure multiple groups, add one entry per group with the same app ID.
7. Select `Brightness only` for a dimmable lamp or `Brightness and color temperature`
   for a lamp that supports adjustable white temperature.
