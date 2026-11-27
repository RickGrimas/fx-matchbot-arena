---
name: webgl-shader-effects
description: >-
  Use this skill when authoring custom WebGL GLSL shaders, procedural material effects, sweeping coin sheen/gleam animations, Fresnel rim glowing, holographic finishes, and high-performance mobile post-processing in Three.js.
---

# WebGL Shader Effects & Visual Animations

Use this skill to implement custom GLSL vertex and fragment shaders in Three.js, with focus on procedural lighting, shiny metallic gleams, edge rim effects, and mobile-optimized execution.

---

## 1. Core Principles of WebGL Shaders

1. **Precision**: Always declare `precision mediump float;` for mobile fragment shaders unless high precision logarithmic depth or minute UV calculations are required.
2. **Branching**: Avoid conditional `if / else` branching inside fragment loops. Use `step()`, `smoothstep()`, `mix()`, and `clamp()`.
3. **Texture Reads**: Avoid dependent texture fetches in loops.
4. **Uniform Naming Convention**:
   * `uTime`: Elapsed time in seconds (`float`).
   * `uResolution`: Viewport resolution (`vec2`).
   * `uPointer`: Normalized pointer coordinates (`vec2`).
   * `uColor`: Base effect tint (`vec3`).

---

## 2. Animated Sweeping Gleam / Sheen Shader

This shader creates a diagonal highlight beam across a coin or badge face without expensive bloom passes:

```glsl
// Fragment Shader (gleamFragment.glsl)
precision mediump float;

uniform sampler2D uMap;
uniform float uTime;
uniform vec3 uGleamColor;
uniform float uGleamWidth;
uniform float uGleamSpeed;

varying vec2 vUv;
varying vec3 vNormal;
varying vec3 vViewPosition;

void main() {
    vec4 baseTex = texture2D(uMap, vUv);

    // 1. Calculate sweeping diagonal line across UV space
    // Cycle repeats every 3 seconds
    float cycle = mod(uTime * uGleamSpeed, 3.0);
    float sweepCoord = vUv.x + vUv.y; // 45-degree angle
    float dist = abs(sweepCoord - cycle);

    // 2. Smooth symmetric band for the gleam
    float gleamIntensity = smoothstep(uGleamWidth, 0.0, dist);

    // 3. Add specular hot-spot in the center of the beam
    float coreIntensity = smoothstep(uGleamWidth * 0.3, 0.0, dist) * 1.5;

    // 4. Combine base texture with tinted metallic sheen
    vec3 sheen = (uGleamColor * gleamIntensity) + (vec3(1.0) * coreIntensity);
    vec3 finalColor = baseTex.rgb + sheen * baseTex.a;

    gl_FragColor = vec4(finalColor, baseTex.a);
}
```

```javascript
// Three.js ShaderMaterial setup
import * as THREE from 'three';

export function createGleamShaderMaterial(texture) {
  return new THREE.ShaderMaterial({
    uniforms: {
      uMap: { value: texture },
      uTime: { value: 0.0 },
      uGleamColor: { value: new THREE.Color('#FFF5D0') },
      uGleamWidth: { value: 0.25 },
      uGleamSpeed: { value: 1.2 }
    },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vNormal;
      varying vec3 vViewPosition;

      void main() {
        vUv = uv;
        vNormal = normalize(normalMatrix * normal);
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        vViewPosition = -mvPosition.xyz;
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: `
      precision mediump float;
      uniform sampler2D uMap;
      uniform float uTime;
      uniform vec3 uGleamColor;
      uniform float uGleamWidth;
      uniform float uGleamSpeed;
      varying vec2 vUv;

      void main() {
        vec4 baseTex = texture2D(uMap, vUv);
        float cycle = mod(uTime * uGleamSpeed, 3.0);
        float sweepCoord = vUv.x + vUv.y;
        float dist = abs(sweepCoord - cycle);
        float gleamIntensity = smoothstep(uGleamWidth, 0.0, dist);
        float coreIntensity = smoothstep(uGleamWidth * 0.3, 0.0, dist) * 1.5;
        vec3 sheen = (uGleamColor * gleamIntensity) + (vec3(1.0) * coreIntensity);
        gl_FragColor = vec4(baseTex.rgb + sheen * baseTex.a, baseTex.a);
      }
    `,
    transparent: true
  });
}
```

---

## 3. Fresnel Edge Glow (Metallic & Holographic Rim)

Use the Fresnel effect to highlight 3D curvature and emphasize metallic coin borders:

```glsl
// GLSL Fresnel calculation snippet
float calculateFresnel(vec3 normal, vec3 viewDirection, float power) {
    float nDotV = max(dot(normalize(normal), normalize(viewDirection)), 0.0);
    return pow(1.0 - nDotV, power);
}

// In main():
vec3 viewDir = normalize(vViewPosition);
float fresnel = calculateFresnel(vNormal, viewDir, 3.0);
vec3 rimHighlight = vec3(1.0, 0.85, 0.4) * fresnel * 1.2;
finalColor += rimHighlight;
```

---

## 4. Procedural Coin Reeding / Milling Normal Shader

Generates realistic coin edge ridges purely through procedural math:

```glsl
// Generates ridges along UV.x
float generateReeding(vec2 uv, float count) {
    float wave = sin(uv.x * count * 6.283185);
    return smoothstep(-0.2, 0.2, wave);
}
```

---

## 5. Shader Performance & Optimization Guidelines

| Metric | Target | Optimization Technique |
| :--- | :--- | :--- |
| **Instructions** | < 50 instructions in Fragment | Precompute values in Vertex Shader and pass via `varying`. |
| **Looping** | Fixed loop bounds | Unroll loops where possible; avoid dynamic loop indices. |
| **Math** | Fast approximation | Use `pow()` with integer exponents; substitute `normalize()` where inputs are already normal. |
| **Mobile Bloom** | 0 ms overhead | Use additive procedural gleams on the material rather than full-screen post-processing. |
