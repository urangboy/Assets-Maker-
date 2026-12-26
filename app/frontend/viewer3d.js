import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export class Studio3DViewer {
  constructor(canvas) {
    this.canvas = canvas;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#eae7df');

    const w = canvas.clientWidth || 720;
    const h = canvas.clientHeight || 560;
    this.camera = new THREE.PerspectiveCamera(42, w / h, 0.05, 100);
    this.camera.position.set(0.0, 1.15, 2.85);

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(w, h, false);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.target.set(0, 0.88, 0);
    this.controls.update();

    const hemi = new THREE.HemisphereLight(0xffffff, 0xc9c2b2, 1.25);
    this.scene.add(hemi);
    const dir = new THREE.DirectionalLight(0xfffaf2, 1.65);
    dir.position.set(2.5, 4.0, 3.2);
    this.scene.add(dir);
    const rim = new THREE.DirectionalLight(0xdbe8ef, 0.75);
    rim.position.set(-2.5, 2.0, -2.5);
    this.scene.add(rim);

    const grid = new THREE.GridHelper(6, 16, 0xbab3a6, 0xd8d2c6);
    this.scene.add(grid);

    this.loader = new GLTFLoader();
    this.currentRoot = null;
    this.skeletonHelper = null;
    this.mixer = null;
    this.actions = {};
    this.activeAction = null;
    this.wireframe = false;
    this.clock = new THREE.Clock();

    window.addEventListener('resize', () => this.resize());
    this._animate();
  }

  resize() {
    const parent = this.canvas.parentElement;
    if (!parent) return;
    const w = parent.clientWidth || 720;
    const h = 560;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h, false);
  }

  loadGLB(url) {
    return new Promise((resolve, reject) => {
      this.loader.load(
        url,
        (gltf) => {
          if (this.currentRoot) this.scene.remove(this.currentRoot);
          if (this.skeletonHelper) {
            this.scene.remove(this.skeletonHelper);
            this.skeletonHelper = null;
          }
          this.actions = {};
          this.activeAction = null;

          this.currentRoot = gltf.scene;
          this.currentRoot.traverse((obj) => {
            if (obj.isMesh && obj.material) {
              obj.material.flatShading = true;
              obj.material.wireframe = this.wireframe;
              obj.material.needsUpdate = true;
            }
          });
          this.scene.add(this.currentRoot);

          // Center camera cleanly on character bounds
          const box = new THREE.Box3().setFromObject(this.currentRoot);
          const center = box.getCenter(new THREE.Vector3());
          const size = box.getSize(new THREE.Vector3());
          this.controls.target.set(center.x, center.y, center.z);
          this.camera.position.set(center.x, center.y + size.y * 0.12, Math.max(2.2, size.y * 1.65));
          this.controls.update();

          this.skeletonHelper = new THREE.SkeletonHelper(this.currentRoot);
          this.skeletonHelper.visible = false;
          this.scene.add(this.skeletonHelper);

          this.mixer = new THREE.AnimationMixer(this.currentRoot);
          for (const clip of gltf.animations || []) {
            this.actions[clip.name] = this.mixer.clipAction(clip);
          }

          if (this.actions.Idle) {
            this.playClip('Idle');
          } else if (gltf.animations && gltf.animations.length > 0) {
            this.playClip(gltf.animations[0].name);
          }

          resolve({
            animations: (gltf.animations || []).map((c) => c.name),
          });
        },
        undefined,
        (err) => reject(err)
      );
    });
  }

  playClip(name) {
    if (!this.mixer || !this.actions[name]) return false;
    const next = this.actions[name];
    if (this.activeAction && this.activeAction !== next) {
      this.activeAction.fadeOut(0.2);
    }
    next.reset().fadeIn(0.2).play();
    this.activeAction = next;
    return true;
  }

  stopToRestPose() {
    if (!this.mixer) return;
    this.mixer.stopAllAction();
    this.activeAction = null;
  }

  toggleWireframe() {
    this.wireframe = !this.wireframe;
    if (this.currentRoot) {
      this.currentRoot.traverse((obj) => {
        if (obj.isMesh && obj.material) {
          obj.material.wireframe = this.wireframe;
        }
      });
    }
    return this.wireframe;
  }

  toggleSkeleton() {
    if (!this.skeletonHelper) return false;
    this.skeletonHelper.visible = !this.skeletonHelper.visible;
    return this.skeletonHelper.visible;
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    const dt = this.clock.getDelta();
    if (this.mixer) this.mixer.update(dt);
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
