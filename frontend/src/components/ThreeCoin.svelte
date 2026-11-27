<script>
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import * as THREE from 'three';
  import { isAnyModalOpen } from '../stores/navStore';

  const dispatch = createEventDispatcher();

  let containerEl;
  let canvasEl;

  // Three.js instances
  let renderer = null;
  let scene = null;
  let camera = null;
  let coinMesh = null;
  let animId = null;
  let clock = null;
  let gleamLight = null;

  // Robustness states
  let isWebGLAvailable = true;
  let isContextLost = false;

  // Interaction & Physics state (shared between WebGL and CSS 3D Fallback)
  let isDragging = false;
  let hasMoved = false;
  let startX = 0;
  let startY = 0;
  let prevX = 0;
  let prevY = 0;
  let targetRotY = -0.15;
  let targetRotX = 0.1;
  let currentRotY = -0.15;
  let currentRotX = 0.1;
  let velX = 0;
  let velY = 0;
  let currentScale = 1.0;
  let idleTime = 0;

  // Textures
  let frontTexture = null;
  let backTexture = null;

  function checkWebGLSupport() {
    if (typeof window === 'undefined') return true;
    try {
      const testCanvas = document.createElement('canvas');
      return !!(
        window.WebGLRenderingContext &&
        (testCanvas.getContext('webgl') || testCanvas.getContext('experimental-webgl'))
      );
    } catch (e) {
      return false;
    }
  }

  function handleContextLost(e) {
    // CRUCIAL: Prevent Chrome from permanently dropping the canvas with a broken image/sad face
    if (e && e.preventDefault) e.preventDefault();
    if (animId) {
      cancelAnimationFrame(animId);
      animId = null;
    }
    isContextLost = true;
    console.warn('ThreeCoin: WebGL context lost. Gracefully active on CSS 3D fallback.');
    if (typeof window !== 'undefined' && window.reportFxClientError) {
      window.reportFxClientError('WebGL context lost on 3D Coin canvas', {
        component: 'ThreeCoin',
        severity: 'P2',
      });
    }
  }

  function handleContextRestored() {
    console.info('ThreeCoin: WebGL context restored. Re-initializing 3D renderer...');
    isContextLost = false;
    initThree();
  }

  function initThree() {
    if (!containerEl || !canvasEl) return;
    if (!checkWebGLSupport()) {
      isWebGLAvailable = false;
      return;
    }

    const width = containerEl.clientWidth || 320;
    const height = containerEl.clientHeight || 320;

    // Clean up any stale renderer
    if (renderer) {
      try { renderer.dispose(); } catch (_) {}
      renderer = null;
    }

    try {
      // 1. Scene
      scene = new THREE.Scene();

      // 2. Camera - balanced distance and FOV so coin edges are 100% visible and centered
      camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100);
      camera.position.set(0, 0, 5.5);

      // 3. Renderer with high-performance flags & pixel-ratio clamp
      renderer = new THREE.WebGLRenderer({
        canvas: canvasEl,
        alpha: true,
        antialias: true,
        powerPreference: 'high-performance',
        stencil: false,
        depth: true
      });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.35;

      // 4. Streamlined 24K Gold Studio Lighting (Optimized for 60 FPS mobile GPUs)
      const ambientLight = new THREE.AmbientLight(0xfff7e8, 1.5);
      scene.add(ambientLight);

      const frontLight = new THREE.DirectionalLight(0xffffff, 1.5);
      frontLight.position.set(0.2, 0.8, 5.0);
      scene.add(frontLight);

      const keyLight = new THREE.DirectionalLight(0xffe57f, 2.2);
      keyLight.position.set(-2.5, 3.2, 4.0);
      scene.add(keyLight);

      const fillLight = new THREE.DirectionalLight(0x38bdf8, 0.75);
      fillLight.position.set(2.8, -1.8, 3.5);
      scene.add(fillLight);

      // 5. Textures
      const textureLoader = new THREE.TextureLoader();
      frontTexture = textureLoader.load('/images/coins/coin_front_pubg.jpg', () => {
        if (renderer && !isContextLost) {
          try { renderer.render(scene, camera); } catch (_) {}
        }
      });
      frontTexture.colorSpace = THREE.SRGBColorSpace;

      backTexture = textureLoader.load('/images/coins/coin_back_fx.jpg', () => {
        if (renderer && !isContextLost) {
          try { renderer.render(scene, camera); } catch (_) {}
        }
      });
      backTexture.colorSpace = THREE.SRGBColorSpace;

      // 6. Coin Geometry (Optimized 36 segments for smooth curves & low mobile draw calls)
      const radius = 1.68;
      const coinThickness = 0.25;
      const radialSegments = 36;
      const geometry = new THREE.CylinderGeometry(radius, radius, coinThickness, radialSegments);
      geometry.rotateX(Math.PI / 2); // Orient caps along Z axis

      // 7. PBR Materials - MeshStandardMaterial tuned for bright, glowing 24K gold
      const rimMaterial = new THREE.MeshStandardMaterial({
        color: new THREE.Color('#FBBF24'),
        metalness: 0.65,
        roughness: 0.22,
        bumpScale: 0.02
      });

      const frontMaterial = new THREE.MeshStandardMaterial({
        map: frontTexture,
        bumpMap: frontTexture,
        bumpScale: 0.018,
        color: 0xffffff,
        metalness: 0.45,
        roughness: 0.26
      });

      const backMaterial = new THREE.MeshStandardMaterial({
        map: backTexture,
        bumpMap: backTexture,
        bumpScale: 0.018,
        color: 0xffffff,
        metalness: 0.45,
        roughness: 0.26
      });

      coinMesh = new THREE.Mesh(geometry, [rimMaterial, frontMaterial, backMaterial]);
      coinMesh.position.set(0, 0, 0); // Centered freely with equal margins
      scene.add(coinMesh);

      coinMesh.rotation.y = targetRotY;
      coinMesh.rotation.x = targetRotX;

      clock = new THREE.Clock();
      isWebGLAvailable = true;
      isContextLost = false;

      // Start render loop
      if (animId) cancelAnimationFrame(animId);
      animate();
    } catch (err) {
      console.warn('ThreeCoin: WebGL init failed, switching to CSS 3D fallback:', err);
      isWebGLAvailable = false;
    }
  }

  function animate() {
    if (isContextLost || !renderer || !scene || !camera || !coinMesh) return;
    animId = requestAnimationFrame(animate);

    if ($isAnyModalOpen || (typeof document !== 'undefined' && document.hidden)) {
      if (clock) clock.getDelta();
      return;
    }

    const dt = clock ? Math.min(clock.getDelta(), 0.05) : 0.016;

    // 1. Friction / Momentum damping when not dragging (Fast exponential damping)
    if (!isDragging) {
      targetRotY += velX * 60 * dt;
      targetRotX += velY * 60 * dt;
      const damp = Math.exp(-5.0 * dt);
      velX *= damp;
      velY *= damp;

      // Idle gentle float when stationary (centered)
      if (Math.abs(velX) < 0.0005 && Math.abs(velY) < 0.0005) {
        idleTime += dt;
        targetRotY += Math.sin(idleTime * 1.2) * 0.0016;
        coinMesh.position.y = Math.sin(idleTime * 1.8) * 0.03;
      } else {
        coinMesh.position.y = 0;
      }
    }

    // 2. Clamp X tilt to prevent over-inversion
    targetRotX = Math.max(-1.15, Math.min(1.15, targetRotX));

    // 3. Smooth exponential decay interpolation
    currentRotY += (targetRotY - currentRotY) * (1.0 - Math.exp(-14 * dt));
    currentRotX += (targetRotX - currentRotX) * (1.0 - Math.exp(-14 * dt));

    coinMesh.rotation.y = currentRotY;
    coinMesh.rotation.x = currentRotX;

    // 4. Spring recoil scale on tap
    currentScale += (1.0 - currentScale) * (1.0 - Math.exp(-20 * dt));
    coinMesh.scale.set(currentScale, currentScale, currentScale);

    try {
      renderer.render(scene, camera);
    } catch (err) {
      console.warn('ThreeCoin: Safe render catch:', err);
    }
  }

  // --- INTERACTION & POINTER HANDLERS ---
  function onPointerDown(e) {
    isDragging = true;
    hasMoved = false;
    startX = e.clientX;
    startY = e.clientY;
    prevX = e.clientX;
    prevY = e.clientY;
    velX = 0;
    velY = 0;

    const targetEl = canvasEl || containerEl;
    if (targetEl && e.setPointerCapture && e.pointerId) {
      try {
        targetEl.setPointerCapture(e.pointerId);
      } catch (_) {}
    }
  }

  function onPointerMove(e) {
    if (!isDragging) return;

    const dx = e.clientX - prevX;
    const dy = e.clientY - prevY;
    const totalDist = Math.hypot(e.clientX - startX, e.clientY - startY);

    if (totalDist > 7) {
      hasMoved = true;
    }

    const sensitivity = 0.009;
    targetRotY += dx * sensitivity;
    targetRotX += dy * sensitivity;

    velX = dx * sensitivity;
    velY = dy * sensitivity;

    prevX = e.clientX;
    prevY = e.clientY;
  }

  function onPointerUp(e) {
    if (!isDragging) return;
    isDragging = false;

    const targetEl = canvasEl || containerEl;
    if (targetEl && e.releasePointerCapture && e.pointerId) {
      try {
        targetEl.releasePointerCapture(e.pointerId);
      } catch (_) {}
    }

    // Tap detected if movement was minimal
    if (!hasMoved) {
      triggerCoinTap(e.clientX, e.clientY);
    }
  }

  function triggerCoinTap(clientX, clientY) {
    // Recoil bounce
    currentScale = 0.91;
    velX += (Math.random() - 0.5) * 0.04;
    velY += (Math.random() - 0.5) * 0.04;

    dispatch('tap', {
      clientX,
      clientY,
      nativeEvent: null
    });
  }

  // Public quick flip 180° button
  export function flipCoin() {
    targetRotY += Math.PI;
    velX = 0.14;
  }

  function handleResize() {
    if (!containerEl || !renderer || !camera) return;
    const w = containerEl.clientWidth || 280;
    const h = containerEl.clientHeight || 280;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }

  function handleVisibilityChange() {
    if (document.hidden) {
      if (animId) {
        cancelAnimationFrame(animId);
        animId = null;
      }
    } else {
      if (!animId && renderer && scene && camera && coinMesh && !isContextLost) {
        animate();
      }
    }
  }

  onMount(() => {
    isWebGLAvailable = checkWebGLSupport();
    if (canvasEl) {
      canvasEl.addEventListener('webglcontextlost', handleContextLost, false);
      canvasEl.addEventListener('webglcontextrestored', handleContextRestored, false);
    }
    initThree();
    window.addEventListener('resize', handleResize);
    document.addEventListener('visibilitychange', handleVisibilityChange);
  });

  onDestroy(() => {
    if (animId) cancelAnimationFrame(animId);
    window.removeEventListener('resize', handleResize);
    document.removeEventListener('visibilitychange', handleVisibilityChange);

    if (canvasEl) {
      canvasEl.removeEventListener('webglcontextlost', handleContextLost);
      canvasEl.removeEventListener('webglcontextrestored', handleContextRestored);
    }

    // Graceful Three.js cleanup: DO NOT call forceContextLoss() which poisons WebGL
    if (renderer) {
      try { renderer.dispose(); } catch (_) {}
      renderer = null;
    }
    if (coinMesh) {
      try {
        coinMesh.geometry.dispose();
        if (Array.isArray(coinMesh.material)) {
          coinMesh.material.forEach(m => m && m.dispose());
        }
      } catch (_) {}
      coinMesh = null;
    }
    if (frontTexture) {
      try { frontTexture.dispose(); } catch (_) {}
      frontTexture = null;
    }
    if (backTexture) {
      try { backTexture.dispose(); } catch (_) {}
      backTexture = null;
    }
  });
</script>

<div 
  bind:this={containerEl} 
  role="presentation"
  class="relative w-[210px] h-[210px] xs:w-[235px] xs:h-[235px] sm:w-[260px] sm:h-[260px] max-w-full flex items-center justify-center select-none touch-none cursor-grab active:cursor-grabbing"
  on:pointerdown={!isWebGLAvailable || isContextLost ? onPointerDown : null}
  on:pointermove={!isWebGLAvailable || isContextLost ? onPointerMove : null}
  on:pointerup={!isWebGLAvailable || isContextLost ? onPointerUp : null}
  on:pointercancel={!isWebGLAvailable || isContextLost ? onPointerUp : null}
>
  <!-- Clean Subtle Radial Ambient Backdrop -->
  <div class="absolute inset-0 rounded-full bg-[radial-gradient(circle_at_center,rgba(251,191,36,0.12)_0%,transparent_70%)] pointer-events-none"></div>

  <!-- Primary Three.js WebGL Canvas (When WebGL is healthy) -->
  {#if isWebGLAvailable && !isContextLost}
    <canvas 
      bind:this={canvasEl}
      on:pointerdown={onPointerDown}
      on:pointermove={onPointerMove}
      on:pointerup={onPointerUp}
      on:pointercancel={onPointerUp}
      class="w-full h-full block touch-none z-10"
      role="button"
      tabindex="0"
      aria-label="3D FX Coin - Aylantiring va Bosing"
    ></canvas>
  {:else}
    <!-- Seamless High-Fidelity CSS 3D Interactive Coin Fallback (Zero crash, 100% resilient) -->
    <div 
      class="css-3d-coin-scene z-10"
      role="button"
      tabindex="0"
      aria-label="3D FX Coin Fallback - Bosing"
      style="transform: scale({currentScale});"
    >
      <div 
        class="css-3d-coin-disc"
        style="transform: rotateX({-(targetRotX * 57.3).toFixed(1)}deg) rotateY({(targetRotY * 57.3).toFixed(1)}deg);"
      >
        <!-- FRONT FACE: PUBG Spetsnaz Helmet -->
        <div class="coin-face coin-face-front">
          <img 
            src="/images/coins/coin_front_pubg.jpg" 
            alt="PUBG Helmet Coin" 
            class="w-full h-full object-cover rounded-full pointer-events-none select-none" 
            draggable="false"
            loading="eager"
            decoding="async"
          />
          <div class="coin-specular-gleam"></div>
        </div>

        <!-- BACK FACE: FX TDM Monogram -->
        <div class="coin-face coin-face-back">
          <img 
            src="/images/coins/coin_back_fx.jpg" 
            alt="FX Monogram Coin" 
            class="w-full h-full object-cover rounded-full pointer-events-none select-none" 
            draggable="false"
            loading="eager"
            decoding="async"
          />
          <div class="coin-specular-gleam"></div>
        </div>

        <!-- 3D Cylindrical Edge Rim Simulation -->
        <div class="coin-edge-rim"></div>
      </div>
    </div>
  {/if}
</div>

<style>
  .css-3d-coin-scene {
    width: 220px;
    height: 220px;
    -webkit-perspective: 900px;
    perspective: 900px;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: grab;
    transition: transform 0.1s cubic-bezier(0.18, 0.89, 0.32, 1.28);
  }

  .css-3d-coin-scene:active {
    cursor: grabbing;
  }

  .css-3d-coin-disc {
    width: 210px;
    height: 210px;
    position: relative;
    -webkit-transform-style: preserve-3d;
    transform-style: preserve-3d;
    transition: transform 0.08s ease-out;
    border-radius: 50%;
  }

  .coin-face {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    -webkit-backface-visibility: hidden;
    backface-visibility: hidden;
    box-shadow: 
      0 0 0 3px #ca8a04,
      0 0 0 5px #facc15,
      0 0 25px rgba(250, 204, 21, 0.55),
      inset 0 0 15px rgba(0, 0, 0, 0.6);
  }

  .coin-face-front {
    -webkit-transform: rotateY(0deg) translateZ(1px);
    transform: rotateY(0deg) translateZ(1px);
  }

  .coin-face-back {
    -webkit-transform: rotateY(180deg) translateZ(1px);
    transform: rotateY(180deg) translateZ(1px);
  }

  .coin-edge-rim {
    position: absolute;
    inset: -2px;
    border-radius: 50%;
    border: 3px solid #eab308;
    pointer-events: none;
    box-shadow: 0 0 16px rgba(234, 179, 8, 0.6);
  }

  .coin-specular-gleam {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.45) 0%, transparent 45%, rgba(250, 204, 21, 0.25) 100%);
    pointer-events: none;
  }
</style>
