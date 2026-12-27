# How the program decides

[Українська](logic.md) · **English**

Omyn keeps answering three questions: who will come close to whom, how dangerous it is, and what to do. This page explains every formula behind the answers, where the numbers come from, and where trust in them should end.

> This is a learning simulator. It is not certified and must not be used for real flights.

```mermaid
flowchart LR
  A[Everyone's path<br>90 s ahead] --> B[Encounters:<br>where and when is closest]
  B --> C[Alert level<br>by time to violation]
  B --> D[Risk<br>from 0 to 1]
  C --> E[Advice:<br>a manoeuvre flown ahead]
  D --> E
```

The units are the same everywhere: metres (`x` to the east, `y` to the north), seconds, m/s, degrees clockwise from north. All the numbers live in [`omyn/core/config.py`](../omyn/core/config.py) and are listed [at the end](#numbers). The test `tests/test_docs.py` keeps this page in step with the code.

## Safe distance

**Well Clear** is a cylinder around an aircraft where nobody else should be: a radius on the map and a height up and down. **NMAC** is a smaller cylinder inside it: a near mid-air collision, not a hit yet, but almost.

| Who meets whom | Well Clear | NMAC | Source |
|---|---|---|---|
| A drone and a plane or a helicopter | 610 × 76 m | 152 × 30 m | ASTM F3442, the numbers come from the review [1] |
| Two drones | 30 × 15 m | 15 × 4.6 m | Well Clear is a candidate from a report for the FAA [2], there is no standard yet. NMAC is from [3] |
| A drone and a tower, a crane, a no-fly zone | 30 × 15 m from the edge | 15 × 4.6 m from the edge | Our number: the standards do not cover obstacles |

610 m was chosen so that, with no manoeuvre at all, about one encounter in ten would go from this distance to NMAC [2].

## The path of an aircraft

The forecast and the flight come from the same path, so the program cannot promise one thing and show another. Code: [`motion`](../omyn/core/motion).

A path is made of straight lines and arcs. After time $t$ from the start of a leg, where $v$ is the speed, $a$ the acceleration, $\omega$ the turn rate and $c$ the course:

```math
\text{line:}\quad s = vt + \tfrac{1}{2}at^2,\qquad x = x_0 + s\sin c,\qquad y = y_0 + s\cos c
```

```math
\text{arc:}\quad R = \frac{v}{\omega},\qquad x = x_0 + R\,(\cos c - \cos(c+\omega t)),\qquad y = y_0 + R\,(\sin(c+\omega t) - \sin c)
```

- **Turning to a point.** An arc until the nose looks at the point, then straight. Of the two sides we take the faster one.
- **Stopping at the end.** The highest speed from which the aircraft can still brake within the distance $d$ if it speeds up first: $v = \sqrt{a d + v_0^2/2}$.
- **Altitude.** An aircraft keeps the planned altitude, but climbs and descends no faster than it can. A drone also never goes below the minimum altitude of the district plus a 5 m margin. It starts climbing early before a higher district: at the moment $t$ it must be no lower than

```math
h(t) = \max_{\tau \ge t}\,\bigl(h_{\min}(\tau) - v_{\text{climb}}\,(\tau - t)\bigr)
```

- **Coming back to the line.** At an angle of up to 45°, or a smaller one when the line is so near that the two arcs have to meet.

## Where and when they come close

This is the closest point of approach, CPA. Code: [`encounter/geometry.py`](../omyn/core/encounter/geometry.py).

We split the forecast into half-second intervals and treat the motion within each as uniform. The relative position of two aircraft is then a line $`\vec d(s) = \vec a + s\,\vec b`$ with $s$ from 0 to 1. The distance is measured not in metres but in safe distances: on the map we divide by the radius of Well Clear, in altitude by its height. This way 610 m aside and 76 m up weigh the same.

**The closest point** of an interval and the distance there:

```math
s^* = \mathrm{clip}\!\left(-\frac{\vec a\cdot\vec b}{\vec b\cdot\vec b},\,0,\,1\right),\qquad q = \lvert \vec a + s^*\,\vec b\rvert
```

$q = 0$ is a hit, $q < 1$ is certainly a violation of Well Clear. Near the edges of the cylinder a violation happens even when $q$ is a little more than 1, so entering it is worked out separately.

**Entering the cylinder.** On the map the aircraft is inside the circle between the roots of $`\lvert\vec a_{xy} + s\,\vec b_{xy}\rvert^2 = 1`$. In altitude it is inside the layer while $`\lvert a_z + s\,b_z\rvert < 1`$. A violation starts when the two intervals overlap for the first time.

**The error.** On an arc an aircraft leaves the straight line by at most $`v\,\omega\,\Delta t^2/8`$. The most agile drone, 27 m/s and 40° per second, leaves it by 0.6 m in half a second.

**The kind of meeting** depends on the angle between the courses at the closest point: less than 70° is overtaking, as in the ICAO rules; more than 150° is head-on, which is our number; the rest is crossing.

## Alert levels

A level depends only on the time left to a violation of Well Clear. Code: [`alerts`](../omyn/core/alerts/__init__.py).

| Level | When |
|---|---|
| Caution | no more than 55 s to a violation |
| Dangerous approach | no more than 25 s |
| Too close | the other one is already inside Well Clear |
| Critically close | the other one is already inside NMAC |

55 and 25 s come from the settings of NASA DAIDALUS [4], but those are for large unmanned aircraft. For small drones the standard gives no time, so here it is our assumption.

A level goes up at once and goes down only after 4 s of calm, so that the alert does not blink.

## Risk

The risk does not replace the level: the level says when to act, and the risk says what is more dangerous and how careful the choice of a manoeuvre should be. This is our formula, the standards have no such number. Code: [`risk.py`](../omyn/core/risk.py).

```math
\text{risk} = \max_t \frac{1 - t/T}{1 + q(t)^2}\;\cdot\;\Bigl(1 - w\,\bigl(1 - \min(v/V,\,1)\bigr)\Bigr)
```

- $t$ is when it happens, $T = 90$ s is the length of the forecast. The later, the smaller the risk.
- $q$ is the distance at that moment, in safe distances.
- $v$ is the closing speed, $V = 100$ m/s, $w = 0.2$. A slow one is easier to avoid, but the speed weighs one fifth at most.

A hit right now at high speed is 1. The edge of Well Clear right now is 0.5. Something at the very end of the forecast is 0.

With several threats we take the largest risk. An average would shrink with every distant aircraft, and a sum would turn several distant ones into a danger.

Next to the risk the program shows its reasons: the time, the distance on the map, the distance in altitude and the closing speed.

## Which manoeuvre to advise

Code: [`advisor`](../omyn/core/advisor). The program does not guess, it tries: it draws the real path after each manoeuvre, with the turn and the climb, and measures how close it passes to everyone.

**1. What we try.** Keep flying; climb or descend by 10–60 m; turn right or left by 15–90°; fly slower or faster; hover, if the aircraft can. Never below the minimum altitude and never above 120 m, the limit for an ordinary drone in the EU [6]. If none of this helps, we try sharper turns, up to 180°, together with speeding up.

**2. What the others will do.** We do not know for sure, so we count six cases: everyone flies as now; everyone drifts by 15° to the right, to the left, by 10 m up, down; those who have already been advised follow the advice.

**3. The payoff** of each pair "manoeuvre and case", where $q$ is the smallest distance:

```math
u = \begin{cases} 0.8 + 0.2\cdot\mathrm{clip}\!\left(\dfrac{q-1}{0.25},0,1\right) & \text{Well Clear is kept}\\[2ex] 0.5\cdot\bigl(0.7\min(q,1) + 0.3\,\overline{\min(q(t),1)}\bigr) & \text{violated}\end{cases}
```

A violation is always worse than any safe option. Of two violations the better one keeps a larger distance and parts sooner: the bar on top is the average over the forecast.

**4. The criterion.** How six cases become one score depends on the risk: the higher it is, the more careful the choice.

| Risk | Criterion | Score of a manoeuvre |
|---|---|---|
| up to 0.3 | Laplace | $`\mathrm{mean}_j\, u_{ij}`$: all cases are equally likely |
| 0.3–0.7 | Hurwicz | $\alpha\min_j u_{ij} + (1-\alpha)\max_j u_{ij}$, where $\alpha$ is the risk itself, kept between 0.4 and 0.9 |
| above 0.7 | Wald | $\min_j u_{ij}$: the best of the worst cases |
| above 0.7, when the worst cannot be avoided | Savage | $`1 - \max_j\,(\max_k u_{kj} - u_{ij})`$: the smallest regret |

**5. The cost of a manoeuvre** is subtracted from the score, multiplied by $(1 - \text{risk})$: when it is calm, it matters how much the manoeuvre disturbs the flight, and in danger it hardly does.

| Manoeuvre | Cost |
|---|---|
| Up or down by $h$ metres | $`0.0015\,h`$, and $0.005$ more for going up: manned aircraft fly higher |
| A turn by $\varphi$ degrees | $`0.001\,\varphi`$, and $0.01$ more to the left |
| Another speed $v$ instead of $v_0$ | $`0.1\,\lvert v/v_0 - 1\rvert`$ |
| Hovering | $0.08$ |

**6. The rules of the air** [5] weigh more than the score but less than safety:

- head-on: both turn right;
- overtaking: the one behind passes on the right, the one in front keeps flying;
- crossing: the one who has the other on the right gives way and does not pass in front;
- a drone always gives way to a plane and a helicopter, whichever side they are on [6].

The program advises a manoeuvre by the rules only if it keeps Well Clear even when the other one follows the same rules. Otherwise the best score wins.

**7. The advice does not jump.** It changes only when another manoeuvre is better by at least 0.05 or the previous one is no longer safe.

### Example: head-on

The ready-made scenario "Head-on", second 12. A fixed-wing drone flies north at 25 m/s and 110 m. A plane comes towards it at 50 m/s and 130 m. A violation is 54.6 s away, and if nothing is done, they will pass 60 m apart on the map and 20 m in altitude: $q = 0.28$.

The risk is 0.27, so Laplace is used. The payoff in each case and the score with the cost:

<!-- example: the numbers are checked by tests/test_docs.py -->

| Manoeuvre | as now | all right | left | up | down | as advised | Score |
|---|---|---|---|---|---|---|---|
| Keep flying | 0.24 | 0.97 | 1.00 | 0.28 | 0.20 | 0.24 | 0.49 |
| Right by 90° | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 |
| Left by 60° | 1.00 | 0.95 | 1.00 | 1.00 | 1.00 | 1.00 | 0.94 |
| Descend by 60 m | 0.85 | 1.00 | 1.00 | 0.95 | 0.47 | 0.85 | 0.79 |

The left turn scores one hundredth higher because it is smaller. But by the rules both turn right when head-on, and that is safe too, so the program advises **right by 90°**.

## When to act

- Advice is updated every half a second. If many drones are in danger, we work on four at a time, the most urgent ones.
- In the "Only advises" mode the decision is the operator's. In the "Acts by itself" mode the program waits for the operator for 10 s, and for 3 s in danger. If the last safe manoeuvre would be gone by then, it does not wait.
- The drone comes back to its route after the closest point, as soon as the way back is free: we try after 0, 3, 6 … 45 s and take the first moment from which they pass no closer than the advice promised, or, if there is none, at least with a 5% margin over Well Clear.

## The neural network

In the first version of the program a neural network was meant to refine the risk. It was tested on 10,000 encounters it had never seen, next to one-line rules:

| | Squared error, less is better | ROC AUC, more is better |
|---|---|---|
| Rule "closer than 34 m now" | 0.0606 | 0.764 |
| Rule "the forecast says closer than 32 m" | **0.0397** | **0.960** |
| Neural network | 0.0451 | 0.946 |

The network lost to a rule that simply looks at the forecast. So the new program has none, and the risk comes from a formula that can be explained. The network, its training and its evaluation are kept under the tag [`v0.9.0`](https://github.com/gxddvn/isppr-uav-wellclear/tree/v0.9.0).

## What the program cannot do

- **It knows everyone's plans.** The forecast takes the real route of each aircraft. In life it would have to be measured by sensors, with errors. The unknown here is only four small drifts, and all the others make them together.
- **There is no wind, no GPS error and no radio delay.** A drone starts a manoeuvre at once.
- **The ground is flat, and buildings are not obstacles.** The map shows streets, but the program does not know how tall the buildings are. Only the obstacles placed on the scene count.
- **The aircraft are simplified.** They turn at a constant rate, and the climb does not depend on the speed. Some of the limits are our assumptions, marked so in `config.py`.
- **Only drones get advice.** Planes and helicopters keep flying as they were.
- **The distance between two drones and the alert times are not a standard.** The first is a candidate from research, the second comes from a scheme for large unmanned aircraft.
- **Not everything can be saved.** We ran 210 random scenes where the program acts by itself. Well Clear was violated in four, and in all of them the aircraft were too close at the very start. This checks our model, it does not prove safety in life.

## Numbers

"Ours" means there is no source: the number was chosen so that the scenarios behave plausibly.

| Name in `config.py` | Value | What it is | Source |
|---|---|---|---|
| `STEP_S` | 0.05 s | one step of the flight | ours |
| `FORECAST_S` | 90 s | length of the forecast | ours |
| `FORECAST_STEP_S` | 0.5 s | intervals of the forecast | ours |
| `RETURN_COURSE` | 45° | angle of coming back to the route | ours |
| `MIN_ALTITUDE` | 30 m | minimum altitude where a district does not say otherwise | ours |
| `MIN_ALTITUDE_MARGIN` | 5 m | margin above the minimum altitude | ours |
| `WELL_CLEAR_MANNED` | 610 × 76 m | a drone and a manned aircraft | [1] |
| `NMAC_MANNED` | 152 × 30 m | a drone and a manned aircraft | [1] |
| `WELL_CLEAR_DRONES` | 30 × 15 m | two drones | candidate [2] |
| `NMAC_DRONES` | 15 × 4.6 m | two drones | [3] |
| `WELL_CLEAR_OBSTACLE` | 30 × 15 m | from the edge of an obstacle | ours |
| `NMAC_OBSTACLE` | 15 × 4.6 m | from the edge of an obstacle | ours |
| `OVERTAKING` | 70° | a smaller angle between courses is overtaking | [5] |
| `HEAD_ON` | 150° | a larger one is head-on | ours |
| `FAR_AWAY` | 3 | farther than this many Well Clear is not examined closely | ours |
| `WARNING_S` | 55 s | "Caution" | [4], for large ones |
| `DANGER_S` | 25 s | "Dangerous approach" | [4], for large ones |
| `ALERT_EVERY_S` | 0.25 s | how often threats are checked | ours |
| `HOLD_S` | 4 s | how long a level is held after the danger has passed | [4] |
| `FAST_CLOSING` | 100 m/s | $V$ in the risk | ours |
| `CLOSING_WEIGHT` | 0.2 | $w$ in the risk | ours |
| `CLIMBS` | 10, 20, 30, 40, 50, 60 m | how far up and down we try | ours |
| `TURNS` | 15, 30, 45, 60, 90° | how far we turn | ours |
| `SPEEDS` | 0.5, 0.75, 1.25, 1.5 | how many times we change the speed | ours |
| `ESCAPE_TURNS` | 15, 30, 45, 60, 90, 120, 150, 180° | turns with speeding up when nothing else helps | ours |
| `LARGEST_TURN` | 180° | a larger one cannot be asked for | ours |
| `SMALLEST_CHANGE` | 1 | a smaller change of altitude or speed is not a manoeuvre, m or m/s | ours |
| `CEILING` | 120 m | we do not take a drone higher | [6] |
| `GUESS_TURN` | 15° | how far the others may drift | ours |
| `GUESS_CLIMB` | 10 m | and this far | ours |
| `GUESS_FOR` | 8 | for this many of the nearest ones | ours |
| `SPARE_ZONES` | 1.25 | a larger margin, in Well Clear, is not needed | ours |
| `SAFE_PAYOFF` | 0.8 | the payoff at the very edge of Well Clear | ours |
| `WORST_PAYOFF` | 0.5 | the most a violation can get | ours |
| `WEIGHT_USUAL` | 0.3 | weight of the average distance in a violation | ours |
| `CAUTIOUS_RISK` | 0.7 | above it Wald or Savage | ours |
| `CALM_RISK` | 0.3 | below it Laplace | ours |
| `PESSIMISM` | 0.4, 0.9 | limits of $\alpha$ in Hurwicz | ours |
| `CLEARLY_BETTER` | 0.05 | a manoeuvre better by this much changes the advice | ours |
| `COST_CLIMB` | 0.0015 | cost of a metre of altitude | ours |
| `COST_TURN` | 0.001 | cost of a degree of a turn | ours |
| `COST_SPEED` | 0.1 | cost of doubling the speed | ours |
| `COST_HOVER` | 0.08 | cost of hovering | ours |
| `COST_LEFT` | 0.01 | extra for a left turn | ours |
| `COST_UP` | 0.005 | extra for a climb | ours |
| `ADVISE_EVERY_S` | 0.5 s | how often advice is updated | ours |
| `ADVISE_AT_ONCE` | 4 | for how many drones at a time | ours |
| `SILENCE_WARNING_S` | 10 s | how long we wait for the operator | ours |
| `SILENCE_DANGER_S` | 3 s | and how long in danger | ours |
| `RETURN_ZONES` | 1.05 | margin on the way back, in Well Clear | ours |
| `RETURN_WITHIN_S` | 80 s | we do not plan a return later than this | ours |
| `RETURN_SEEN_S` | 150 s | how far ahead the return is checked | ours |
| `RETURN_AFTER_S` | 0, 3, 6, 10, 15, 20, 30, 45 s | when we try to come back after the closest point | ours |

Limits of the aircraft: the lowest, the highest and the usual speed, m/s; climb and descent, m/s; turn, degrees per second; acceleration, m/s². The source of each number is in the comments of `config.py`.

| Name in `config.py` | Aircraft | Numbers |
|---|---|---|
| `QUADCOPTER` | quadcopter | 0, 21, 15; 8, 6; 25; 4 |
| `FPV` | FPV drone | 0, 27, 20; 9, 9; 40; 6 |
| `WING` | fixed-wing drone | 14, 36, 22; 4, 5; 13; 2 |
| `PLANE` | plane | 27, 64, 50; 3.7, 5; 3; 1 |
| `HELICOPTER` | helicopter | 0, 56, 45; 5, 5; 3; 2 |

## Sources

1. M. Riedel, "A Review of Detect and Avoid Standards for Unmanned Aircraft Systems", Aerospace 12(4):344, 2025: [mdpi.com](https://www.mdpi.com/2226-4310/12/4/344). The standard itself, ASTM F3442, is paid, and we have not read its text.
2. ASSURE A68, "Validate sUAS DAA Well Clear Requirements", a report for the FAA, 2025: [PDF](https://www.assureuas.org/wp-content/uploads/2022/11/ASSURE_A68_FinalReport_v2.pdf).
3. A. Weinert, "A Quantitatively Derived NMAC Analog for Smaller UAS", 2020: [Zenodo](https://zenodo.org/records/4058856).
4. NASA DAIDALUS, [settings for DO-365B](https://github.com/nasa/daidalus/blob/master/Configurations/DO_365B_no_SUM.conf). We took the numbers, not the code.
5. Rules of the air: ICAO Annex 2, 3.2.2, and the same text in Europe, [SERA.3210](https://www.legislation.gov.uk/eur/2012/923/annex/adopted).
6. Regulation (EU) 2019/947, [UAS.OPEN.010 and UAS.OPEN.060](https://www.legislation.gov.uk/eur/2019/947/annex/part/A/adopted).
