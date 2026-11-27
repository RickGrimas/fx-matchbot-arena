---
name: threejs-3d-rendering
description: >-
  Use this skill when developing, optimizing, or debugging Three.js and WebGL 3D scenes, including PBR materials (MeshPhysicalMaterial, metallic/roughness workflows, gold coin rendering, anisotropy), HDR environment maps, AgX tone mapping, 60 FPS mobile performance, and inertia-based touch interactions.
---

# Three.js 3D Rendering & PBR Best Practices

Use this skill to implement photorealistic 3D rendering and smooth interactive WebGL experiences with maximum fidelity and 60 FPS mobile performance.

---

## 1. Physically Based Rendering (PBR) & Materials

### Material Selection: Standard vs. Physical
* **`MeshStandardMaterial`**: Use for standard non-metal and basic metallic objects where memory and draw performance are paramount.
* **`MeshPhysicalMaterial`**: Use for premium realistic materials (gold coins, glass, automotive paint, gems). It adds:
  * `.anisotropy` (vital for radial/brushed metal lathe lines on minted coins).
  * `.clearcoat` & `.clearcoatRoughness` (lacquer/proof coin gloss).
  * `.iridescence` (thin-film rainbow interference).
  * `.transmission` (physical glass/liquids).

### Realistic Gold Coin Material Formula
Pure metals have **zero diffuse reflectance**; their color is defined entirely by specular reflections tinted by the metal's albedo:

```javascript
import * as THREE from 'three';

export function createRealisticGoldMaterial(envMap) {
  const goldMaterial = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color('#FFDF73'), // Physically balanced gold albedo
    metalness: 1.0,                    // 100% metallic (conductor)
    roughness: 0.18,                   // Low roughness for polished mint finish
    envMap: envMap,
    envMapIntensity: 1.5,              // Boost reflection vibrancy
    clearcoat: 0.2,                    // Subtle protective mint lacquer
    clearcoatRoughness: 0.1,
    anisotropy: 0.6,                   // Radial reflection streaks
    anisotropyRotation: 0.0,
    reflectivity: 1.0,
  });

  return goldMaterial;
}
```

---

## 2. Environment Maps & Lighting Setup

Metals appear black or flat yellow without an HDR environment map to reflect.

### Modern Environment & Tone Mapping Pipeline
```javascript
import * as THREE from 'three';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';

export function setupSceneEnvironment(renderer, scene, hdrPath) {
  // 1. Color Management & AgX Tone Mapping
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.AgXToneMapping; // Prevents orange burnout in gold highlights
  renderer.toneMappingExposure = 1.1;

  // 2. Load HDR Environment
  new RGBELoader().load(hdrPath, (texture) => {
    texture.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = texture; // Automatically prefiltered via internal PMREM
  });

  // 3. Three-Point Studio Lighting
  const keyLight = new THREE.DirectionalLight(0xfff6e5, 2.5);
  keyLight.position.set(4, 5, 4);
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0xdbe9f6, 1.0);
  fillLight.position.set(-4, 2, -2);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0xffffff, 3.0);
  rimLight.position.set(0, -3, -5); // Emphasizes coin reeding / milled edges
  scene.add(rimLight);
}
```

---

## 3. High-Fidelity Coin Geometry & Reeding

* **Edge Reeding / Knurling**: Instead of creating thousands of geometric teeth along the edge, apply a procedural high-frequency bump/normal map along the cylindrical UV coordinates to maintain low polygon count with 60 FPS rendering.
* **Chamfered Edges**: Real coins have beveled lips. Avoid hard 90° cylinder edges.

---

## 4. Smooth Interaction: Inertia, Damping & Touch

### Framerate-Independent Damping Loop
```javascript
// Exponential decay damping (consistent across 60Hz, 120Hz, and mobile)
function damp(current, target, lambda, delta) {
  return THREE.MathUtils.lerp(current, target, 1.0 - Math.exp(-lambda * delta));
}

export class SmoothRotator {
  constructor(mesh, domElement) {
    this.mesh = mesh;
    this.domElement = domElement;
    this.targetRotation = { x: 0, y: 0 };
    this.isDragging = false;
    this.pointerPos = { x: 0, y: 0 };
    this.velocity = { x: 0, y: 0 };

    this.initEvents();
  }

  initEvents() {
    this.domElement.style.touchAction = 'none'; // Prevent mobile gesture conflict

    this.domElement.addEventListener('pointerdown', (e) => {
      this.isDragging = true;
      this.domElement.setPointerCapture(e.pointerId);
      this.pointerPos = { x: e.clientX, y: e.clientY };
      this.velocity = { x: 0, y: 0 };
    });

    this.domElement.addEventListener('pointermove', (e) => {
      if (!this.isDragging) return;
      const deltaX = (e.clientX - this.pointerPos.x) * 0.008;
      const deltaY = (e.clientY - this.pointerPos.y) * 0.008;

      this.targetRotation.y += deltaX;
      this.targetRotation.x += deltaY;

      this.velocity = { x: deltaX, y: deltaY };
      this.pointerPos = { x: e.clientX, y: e.clientY };
    });

    const stopDrag = () => {
      this.isDragging = false;
    };
    this.domElement.addEventListener('pointerup', stopDrag);
    this.domElement.addEventListener('pointercancel', stopDrag);
  }

  update(delta) {
    if (!this.isDragging) {
      // Apply momentum decay
      this.targetRotation.y += this.velocity.x * 60 * delta;
      this.targetRotation.x += this.velocity.y * 60 * delta;
      this.velocity.x *= Math.pow(0.92, delta * 60);
      this.velocity.y *= Math.pow(0.92, delta * 60);
    }

    this.mesh.rotation.y = damp(this.mesh.rotation.y, this.targetRotation.y, 14, delta);
    this.mesh.rotation.x = damp(this.mesh.rotation.x, this.targetRotation.x, 14, delta);
  }
}
```

---

## 5. Mobile 60 FPS Performance Checklist

1. **Pixel Ratio Clamping**: Always execute `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2.0));`.
2. **WebGL Context Flags**:
   ```javascript
   new THREE.WebGLRenderer({
     powerPreference: 'high-performance',
     antialias: true,
     alpha: true,
     stencil: false,
     depth: true
   });
   ```
3. **Visibility Management**: Use the Page Visibility API (`document.hidden`) to halt `requestAnimationFrame` when the user leaves the tab.
4. **Memory Hygiene**: Call `.dispose()` on all textures, geometries, and materials upon component unmount.
