*This project has been created as part of the 42 curriculum by <login>.*

# Fly-in

## Description

Fly-in routes a fleet of drones through a network of zones, from a
**start hub** to an **end hub**, in as few simulation turns as possible.

The network is read from a text file. Every zone has a type that changes
how drones may use it:

| Type         | Cost to enter | Rule                                          |
|--------------|---------------|-----------------------------------------------|
| `normal`     | 1 turn        | default                                       |
| `priority`   | 1 turn        | preferred by the path finder                  |
| `restricted` | 2 turns       | the drone spends one turn on the connection   |
| `blocked`    | -             | can never be entered                          |

Zones hold at most `max_drones` drones (default 1) and connections carry
at most `max_link_capacity` drones per turn (default 1). The start and end
zones have no capacity limit.

The program:

1. parses and validates the map (any error stops it with the line number
   and the cause);
2. plans every drone with a time-aware A* search over a reservation
   table, so that all capacity rules hold and no deadlock can occur;
3. prints the simulation as a readable turn-by-turn report: one block per
   turn, one line per moving drone, colors and zone-type icons, then a
   final summary.

The whole project is object-oriented, type-annotated, and passes
`flake8` and `mypy` (including `mypy --strict`). No graph library is used:
the graph, Dijkstra and A* are written by hand.

## Instructions

Requirements: Python 3.10 or later.

```bash
make install                 # pip install -r requirements.txt (flake8, mypy, pytest)
make run MAP=maps/hard/02_capacity_hell.txt
make run MAP=maps/easy/02_simple_fork.txt ARGS="--check"
make debug MAP=maps/easy/01_linear_path.txt   # run under pdb
make lint                    # flake8 + mypy with the mandatory flags
make lint-strict             # flake8 + mypy --strict
make test                    # pytest unit tests
make benchmark               # run and validate every subject map
make clean                   # remove caches
```

Direct usage:

```text
python3 fly_in.py <map_file> [--color | --no-color]
                             [--delay SECONDS] [--check]
```

| Option        | Effect                                                              |
|---------------|---------------------------------------------------------------------|
| `--color`     | force ANSI colors (default: only when the output is a terminal)     |
| `--no-color`  | plain text only                                                     |
| `--delay S`   | pause `S` seconds between turns (animation)                         |
| `--check`     | replay the moves with the independent rule checker (on stderr)      |

The exit status is `0` on success and `1` on any error (invalid map,
unreachable end zone, ...). Errors are printed on stderr as
`Error: line <n>: <cause>`.

## Example

Input (`maps/easy/02_simple_fork.txt`):

```text
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

Output of `make run MAP=maps/easy/02_simple_fork.txt` (4 turns, the
optimum):

```text
══════════════════════════════════════
       FLY-IN DRONE SIMULATION
══════════════════════════════════════

Turn 1
🛸 D1 ➤ junction 🔲
🛸 D2 ➤ junction 🔲

Turn 2
🛸 D1 ➤ path_a 🔲
🛸 D2 ➤ path_b 🔲
🛸 D3 ➤ junction 🔲
🛸 D4 ➤ junction 🔲

Turn 3
🛸 D1 ➤ goal 🏁
🛸 D2 ➤ goal 🏁
🛸 D3 ➤ path_a 🔲
🛸 D4 ➤ path_b 🔲

Turn 4
🛸 D3 ➤ goal 🏁
🛸 D4 ➤ goal 🏁

═════════════════════════════════════════
 📌 FLY-IN DRONE SIMULATION REPORT 📌

 Level: easy
 The path: 02_simple_fork
 Optimum: 4 turns
 Max turns allowed to hit the target: 5 ✅

 There were a total of 4 drones
 The simulation did a total of 4 turns
═════════════════════════════════════════
```

Drones that do not move in a turn are omitted. A move toward a restricted
zone takes two turns: first the drone is on the connection, then it lands.
With a restricted end zone and two drones on a capacity-1 connection:

```text
Turn 1
🛸 D1 ➤ start-restrictedZone ✈️  (in flight to restrictedZone)

Turn 2
🛸 D1 ➤ restrictedZone 🏁
🛸 D2 ➤ start-restrictedZone ✈️  (in flight to restrictedZone)

Turn 3
🛸 D2 ➤ restrictedZone 🏁
```

Error example:

```text
$ python3 fly_in.py maps/invalid/invalid_zone_type.txt
Error: line 4: invalid zone type 'lava' (allowed: normal, blocked, restricted, priority)
```

## Algorithm and implementation strategy

### Time-expanded graph

A drone's situation is a pair **(zone, turn)**. From `(u, t)` a drone can:

* **wait**: go to `(u, t + 1)` if `u` still has room at the end of turn
  `t + 1`;
* **move** to a neighbour `v`: go to `(v, t + cost(v))` if the connection
  has room during turn `t + 1` and `v` has room at the end of turn
  `t + cost(v)` (cost 2 for a restricted zone).

Blocked zones are never generated as successors.

### Reservation table (cooperative / prioritized planning)

Drones are planned one after the other. Each computed flight is written in
a `ReservationTable`:

* `zone_usage[(zone, t)]`: drones standing in `zone` at the end of turn `t`;
* `link_usage[(connection, t)]`: drones crossing `connection` during turn `t`.

The next drone only uses the capacity that is left. Consequences:

* every zone and link capacity holds by construction;
* **no deadlock** is possible, because a plan never depends on a later one;
* **strategic waiting** and the **distribution over several paths** come
  for free: if the short path is saturated at turn `t`, the search finds
  that waiting one turn, or taking a longer free path, arrives earlier.

The subject's turn rules map directly to this model: capacity is measured
at the end of a turn, so a zone left during a turn can be entered by
another drone in the same turn (a column advances one step per turn). A
connection toward a restricted zone is reserved only during the departure
turn, so it is free again on the arrival turn, as in the subject's example.

### A* search

For each drone, `PathFinder` runs an A* search from `(start, 0)` and stops
on the first popped state located in the end zone. States are ordered by:

1. `turn + h(zone)`, where `h` is the exact static distance (in turns) to
   the end zone, computed once by a backward Dijkstra. `h` is admissible,
   so the first arrival found is the earliest possible one for this drone;
2. the number of turns spent waiting **outside** the start zone (waiting
   at the start costs nothing to the other drones, waiting elsewhere uses
   capacity);
3. the number of non-priority zones entered, so **priority zones are
   preferred** whenever they are as fast.

Zones from which the end zone cannot be reached (dead ends) are pruned.
The search is bounded by `last reserved turn + h(start) + 1`, because once
all reservations are over the plain shortest path is always free, so the
search always ends. If the end zone cannot be reached at all (disconnected
graph, blocked zones), a `NoPathError` is raised before any planning and
the program prints a clear message.

### Complexity

With `Z` zones, `E` connections, `N` drones and `T` turns:

* static distances (Dijkstra): `O((Z + E) log Z)`, computed once and cached;
* one drone: at most `Z * T` states, so `O((Z + E) * T * log(Z * T))`;
* whole fleet: `O(N * (Z + E) * T * log(Z * T))`. Paths are never
  recomputed during the replay: each drone is planned exactly once.
* memory: the reservation table holds `O(N * T)` entries, plus `O(Z * T)`
  for the search of the current drone.

For example, 200 drones on `hard/03_ultimate_challenge.txt` (211 turns)
are planned in about 3 seconds.

### Results on the subject maps

| Map                            | Drones | Optimum | Fly-in |
|--------------------------------|-------:|--------:|-------:|
| easy/01_linear_path            | 2      | 4       | 4      |
| easy/02_simple_fork            | 4      | 4       | 4      |
| easy/03_basic_capacity         | 4      | 4       | 4      |
| medium/01_dead_end_trap        | 5      | 8       | 8      |
| medium/02_circular_loop        | 6      | 10      | 10     |
| medium/03_priority_puzzle      | 5      | 6       | 6      |
| hard/01_maze_nightmare         | 8      | 13      | 13     |
| hard/02_capacity_hell          | 12     | 16      | 16     |
| hard/03_ultimate_challenge     | 15     | 26      | 26     |

Internally each turn is also kept as a compact move list
(`D1-junction D2-junction`, `D1-start-restrictedZone` while in flight).
`SimulationValidator` replays that list independently of the path finder
(`--check`, `make benchmark`, the tests) and checks every rule (adjacency, blocked zones, restricted transit, zone and
link capacities, delivery of every drone).

### Code layout

```text
fly_in.py                  entry point (FlyInApp: arguments, error handling)
src/parsing/parser.py      MapParser: file -> MapData, with every check
src/core/models.py         Zone, ZoneType, Connection, Drone, Step, MapData
src/core/graph.py          Graph: adjacency lists, backward Dijkstra
src/core/pathfinder.py     ReservationTable and PathFinder (time-aware A*)
src/core/simulation.py     Simulation: plans the fleet, builds the turns
src/core/validator.py      SimulationValidator: independent rule checker
src/core/errors.py         FlyInError, ParserError, NoPathError, ValidationError
src/visual/renderer.py     TerminalRenderer (turn blocks, report) and ColorPainter
maps/                      subject maps, custom map, invalid maps
tests/                     pytest suite (parser, planner, validator, display)
```

## Visual representation

`make run` prints a single display, designed to be read turn by turn (see
the example above):

* **Title banner**, then **one block per turn** (`Turn N`) with one line
  per moving drone: `🛸 D<id> ➤ <zone> <icon>`.
* **Zone-type icons** show at a glance what each move costs: 🔲 normal,
  ⭐ priority, ⚠️ restricted (2 turns), ✈️ drone still on the connection
  toward a restricted zone, 🏁 delivered in the end zone.
* **Colors.** In a terminal, each zone name takes the `color=` of the map.
  Color names are free single words: the usual ones (red, blue, gold,
  crimson, ...) are mapped to ANSI 256-color codes, `rainbow` is drawn as
  a rainbow and unknown names are printed without color. Colors are turned
  off automatically when the output is redirected to a file or a pipe
  (`--color` / `--no-color` force the choice).
* **Final report**: level and map name, optimum and turn budget
  (`1.25 x optimum`, with ✅ or ❌) for the subject maps, number of drones
  and number of turns.
* **Animation.** `--delay 0.5` replays the turns at a readable pace.

## Resources

* Hart, Nilsson, Raphael, *A Formal Basis for the Heuristic Determination
  of Minimum Cost Paths* (1968), the original A* paper.
* D. Silver, *Cooperative Pathfinding* (AIIDE 2005): cooperative A* and
  reservation tables in space-time.
* Dijkstra's algorithm:
  <https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm>
* Multi-agent path finding overview: <https://mapf.info>
* Python documentation: `heapq`, `dataclasses`, `enum`, `argparse`
  (<https://docs.python.org/3/library/>).
* ANSI escape codes: <https://en.wikipedia.org/wiki/ANSI_escape_code>
* mypy: <https://mypy.readthedocs.io>, flake8: <https://flake8.pycqa.org>

### Use of AI

An AI assistant (Claude) was used to:

* review the first version of the parser and simulation and list its bugs;
* discuss and implement the time-expanded A* with a reservation table,
  the validator, the terminal renderer and the test suite;
* draft this README.

Every part was reviewed, tested (`make test`, `make benchmark`) and can be
explained: the planning model is described above and the code is
documented with docstrings.
