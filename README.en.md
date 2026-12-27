<img src="omyn/assets/icon.png" width="72" alt="">

# Omyn

[Українська](README.md) · **English**

[![CI](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml) [![License Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1746c0)](LICENSE)

**A simulator that sees a dangerous encounter between a drone and a plane well in advance and advises where to turn.**

![A drone and a plane fly head-on. The program warns 63 seconds ahead, the operator accepts the advice "right 90°", and they pass each other](docs/pictures/demo.en.gif)

## Download

| [**Windows**](https://github.com/gxddvn/isppr-uav-wellclear/releases/latest/download/Omyn-Windows.zip) | [**Mac**](https://github.com/gxddvn/isppr-uav-wellclear/releases/latest/download/Omyn-Mac.zip) |
|---|---|
| Windows 10 or 11, 64-bit | Apple processor (M1 or later), macOS 15 or later |

About 150 MB, nothing to install: extract and open. The program is free and has no paid signature, so the system asks once more on the first start.

<details>
<summary><b>Windows</b> shows a blue window with a warning</summary>

1. Extract the whole archive. The program does not run from inside it.
2. Open `Omyn.exe`. In the blue window, "Windows protected your PC", click More info, then Run anyway.

If Smart App Control is on, Windows blocks every unsigned program. Do not turn it off for the sake of Omyn: [run the program from its code](#run-it-from-the-code).

</details>

<details>
<summary><b>Mac</b> says it could not verify the program</summary>

1. Drag `Omyn.app` to Applications, open it and click Done.
2. Open System Settings → Privacy & Security, scroll down to Security and click Open Anyway. The button stays there for about an hour after the first attempt.
3. Confirm with your password or fingerprint. From then on the program opens as usual.

</details>

The "Head-on" scene opens. Press Start: in about twelve seconds a threat and advice appear. The other ready-made scenarios are in the menu at the top left.

## What it can do

- **Warns in advance.** It works out everyone's flight 90 seconds ahead and tells who will come close to whom, where and when.
- **Advises a manoeuvre.** It tries more than twenty options: aside, higher, lower, faster, slower. Next to each one you see how far apart they will pass. A person decides, or the program itself.
- **Flies over a real city.** Kyiv is inside, any other city comes from OpenStreetMap. After that no internet is needed.
- **Lets you build your own scene.** Drones, planes, helicopters, towers, cranes, no-fly zones, routes with altitudes. You can rewind the flight and save the scene to a file.

![The editor: a route of six points around a no-fly zone, with the altitude profile below](docs/pictures/editor.en.png)

Seven aircraft at once, the Blueprint theme:

![Several threats at once, each with its own advice](docs/pictures/advice.en.png)

## How it decides

1. **Forecast.** The path of every aircraft 90 seconds ahead, with turns, acceleration and climbs.
2. **Encounters.** The closest point of every pair. It is dangerous when someone enters the Well Clear zone: for a plane that is 610 m aside and 76 m in altitude.
3. **Advice.** Every manoeuvre is flown ahead by the same code as the real flight. The advice is the one that stays safe even if the others drift a little, and leaves the route less than the rest.

The formulas, the sources of the numbers and a worked example: [docs/logic.en.md](docs/logic.en.md).

> [!WARNING]
> This is a learning simulator without certification, do not fly a real aircraft by it. It knows the plans of every aircraft and ignores wind, GPS errors and the height of buildings. [All the limits](docs/logic.en.md#what-the-program-cannot-do).

## How it is built

```mermaid
flowchart LR
  subgraph python ["Python"]
    core["core<br>motion, encounters, advice"]
    data["data<br>cities and projects"]
    session["session<br>flight and commands"]
    core --> session
    data --> session
  end
  subgraph page ["A page in a Qt window, TypeScript"]
    state["state<br>latest snapshot"]
    scene["scene<br>3D, three.js"]
    panels["panels<br>React"]
    state --> scene
    state --> panels
  end
  session <-->|messages| state
```

The core knows nothing about the window or the scene: only Python and NumPy. The messages are described once, in Python, and the types for the page are generated from them. GitHub checks every change on Linux and Windows, builds the program and opens it. More in [CONTRIBUTING.md](CONTRIBUTING.md), in Ukrainian.

## Before and after

The first version, tag [`v0.9.0`](https://github.com/gxddvn/isppr-uav-wellclear/tree/v0.9.0): circles on a map, a risk number in the console, the advice in a separate window. The plane inside the red circle is hard to find.

![The first version: a dark window with a road map, circles and a console](docs/pictures/before.png)

The idea is what remains of it. The logic, the scene and the window are written anew, and the animation at the top shows the same case.

## Run it from the code

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org) 22.12 or newer. uv installs Python 3.12 by itself. It takes about 1.5 GB of disk space, most of it for the Qt window.

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
uv run omyn
```

The first start takes longer: libraries are downloaded and the page is built. From another folder: `uv run --project <path to isppr-uav-wellclear> omyn`.

## License

Author: [gxddvn](https://github.com/gxddvn). The code is under the [Apache License 2.0](LICENSE). Other people's libraries keep their own licenses, listed in [NOTICE](NOTICE). The window is made with Qt and PySide6 under the LGPL 3.0, the texts and where to get the source code are [here](omyn/assets/licenses/README.txt).

Maps: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, under the ODbL 1.0.

<sub>ISPPR-UAV-WellClear is the full name of the project. Omyn comes from the Ukrainian word for "to go around".</sub>
