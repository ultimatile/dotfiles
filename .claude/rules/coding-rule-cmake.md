---
paths:
  - "**/CMakeLists.txt"
  - "**/*.cmake"
  - "**/CMakePresets.json"
---

# CMake

## Keep the project's defaults out of the cache

`set(X <default> CACHE ...)` writes the default into the build directory on the first configure. From then on the cache cannot tell a value the user chose from a default nobody chose, so a later change of the default does not reach existing build directories.

For a value the project may change later, such as the path of a bundled dependency, cache an empty entry and resolve the default on every configure:

```cmake
set(FOO_ROOT "" CACHE PATH "Path to a foo checkout; empty selects the bundled one")
if("${FOO_ROOT}" STREQUAL "")
    set(FOO_ROOT "${PROJECT_SOURCE_DIR}/external/foo")
endif()
```

- `-DFOO_ROOT=<path>` still persists, and the typed cache entry still turns a relative path into an absolute one. A bare `if(NOT DEFINED FOO_ROOT)` without the cache entry loses that conversion.
- `cmake -UFOO_ROOT` returns to the default.

## No compatibility guard for a stale build directory

Some values stay cached whatever the project does: `find_path` / `find_library` results, preset `cacheVariables`, `option()` values, and defaults that an earlier version cached. When a breaking change leaves such a value stale, state the step (delete the build directory and configure again) in the PR and the commit message. Do not add a configure-time check, warning or migration for it.

The reason is cost against audience. A guard is code with tests and exceptions of its own, and it is needed only until the existing build directories are gone. Where the people who hold one can be told directly, the instruction reaches them at no lasting cost. A project whose users cannot be told is the case for a guard, with an issue that says when to remove it.

A review finding that asks for such a guard is usually right about the fact and wrong about the remedy. First check whether the stale value is a default the project cached; if so, fix that as above. Otherwise answer it with the instruction.
