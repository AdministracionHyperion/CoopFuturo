'use client';

import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import styles from './scene-3d.module.css';

const COLOR_OUTER = 0x2e6b38; // --coop-green
const COLOR_INNER = 0x0f9e8f; // --dash-accent-teal

export function Scene3D() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.z = 7.5;

    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setClearColor(0x000000, 0);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    renderer.setSize(window.innerWidth, window.innerHeight);

    const outerGeometry = new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(3.4, 0));
    const outer = new THREE.LineSegments(
      outerGeometry,
      new THREE.LineBasicMaterial({ color: COLOR_OUTER, transparent: true, opacity: 0.22 })
    );
    outer.position.set(1.6, 0.4, -1);

    const innerGeometry = new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(2, 1));
    const inner = new THREE.LineSegments(
      innerGeometry,
      new THREE.LineBasicMaterial({ color: COLOR_INNER, transparent: true, opacity: 0.28 })
    );
    inner.position.set(1.6, 0.4, -1);
    inner.rotation.set(0.4, 0.2, 0);

    scene.add(outer, inner);

    function handleResize() {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    }
    window.addEventListener('resize', handleResize);

    let frame: number | null = null;
    let running = true;

    function renderStaticFrame() {
      outer.rotation.set(0.4, 0.6, 0);
      inner.rotation.set(0.7, -0.3, 0.2);
      renderer.render(scene, camera);
    }

    function tick() {
      if (!running) return;
      outer.rotation.x += 0.0011;
      outer.rotation.y += 0.0016;
      inner.rotation.x -= 0.0009;
      inner.rotation.y -= 0.0021;
      renderer.render(scene, camera);
      frame = requestAnimationFrame(tick);
    }

    function handleVisibility() {
      running = document.visibilityState === 'visible';
      if (running && !reduceMotion) {
        frame = requestAnimationFrame(tick);
      } else if (frame) {
        cancelAnimationFrame(frame);
        frame = null;
      }
    }
    document.addEventListener('visibilitychange', handleVisibility);

    if (reduceMotion) {
      renderStaticFrame();
    } else {
      frame = requestAnimationFrame(tick);
    }

    return () => {
      running = false;
      if (frame) cancelAnimationFrame(frame);
      window.removeEventListener('resize', handleResize);
      document.removeEventListener('visibilitychange', handleVisibility);
      outerGeometry.dispose();
      innerGeometry.dispose();
      outer.material.dispose();
      inner.material.dispose();
      renderer.dispose();
    };
  }, []);

  return <canvas ref={canvasRef} className={styles.canvas} aria-hidden />;
}
