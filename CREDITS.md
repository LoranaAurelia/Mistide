# Mistide 0.3.5 · Source and licensing

This is a selective adaptation of [Glimmer 1.5.2](https://modrinth.com/shader/glimmer-shaders/version/1dD3KC4h) by Josh Britain (jbritain), under MIT. The full upstream notice is in LICENSE-Glimmer.txt. The release archive is pinned by SHA-512 in tools/build.py.

* The pack builder adapts shaders/lib/common/material.glsl to shaders/lib/material.glsl. Changes include explicit integer types, material initialization, and LabPBR channel thresholds.
* The builder selects and extends Glimmer's block.properties. It keeps colorwheel.properties and adapts the Colorwheel vertex and fragment interface. See src/program/geometry.glsl and tools/build.py.
* This build uses its own forward shading, procedural sky, hand color table, fog, weather, water and post-processing. No Glimmer image assets, external LUTs, resource packs, Iris jars, or code from the visual reference packs are bundled.

Mistide and Mistide Skyblock Bridge are distributed under the [MIT License](LICENSE). The original [Glimmer MIT notice](LICENSE-Glimmer.txt) remains in the shader ZIP.

## Format references

- [Iris material formats](https://shaders.properties/current/how-to/pbr_standards/)
- [Dimension mapping](https://shaders.properties/current/reference/miscellaneous/dimension_properties/)
- [Enchantment glint](https://shaders.properties/current/reference/miscellaneous/enchantment_glint/)
- [Iris uniforms](https://shaders.properties/current/reference/uniforms/overview/)
