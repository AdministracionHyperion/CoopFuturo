import type { CSSProperties } from 'react';
import styles from './login.module.css';

export function LoginBackground() {
  return (
    <div className={styles.background} aria-hidden>
      <div className={styles.meshBase} />
      <div className={styles.meshFlow} />
      <div className={`${styles.blob} ${styles.blobOne}`} />
      <div className={`${styles.blob} ${styles.blobTwo}`} />
      <div className={`${styles.blob} ${styles.blobThree}`} />
      <div className={`${styles.blob} ${styles.blobFour}`} />

      <div className={styles.geoStage}>
        <div className={styles.geoLayer}>
          <svg className={styles.geoSvg} viewBox="0 0 400 400" fill="none">
            <g>
              <animateTransform
                attributeName="transform"
                attributeType="XML"
                type="rotate"
                from="0 200 200"
                to="360 200 200"
                dur="48s"
                repeatCount="indefinite"
              />
              <polygon
                points="200,20 360,110 360,290 200,380 40,290 40,110"
                className={styles.geoStrokeHex}
              />
              <polygon
                points="200,60 320,130 320,270 200,340 80,270 80,130"
                className={styles.geoStrokeHexInner}
              />
            </g>
          </svg>
        </div>

        <div className={`${styles.geoLayer} ${styles.geoSpinFast}`}>
          <svg className={styles.geoSvg} viewBox="0 0 400 400" fill="none">
            <circle cx="200" cy="200" r="168" className={styles.geoStrokeRing} />
            <circle cx="200" cy="200" r="140" className={styles.geoStrokeRingDashed} strokeDasharray="8 14" />
          </svg>
        </div>

        <div className={`${styles.geoLayer} ${styles.geoSpinReverse}`}>
          <svg className={styles.geoSvg} viewBox="0 0 400 400" fill="none">
            <rect
              x="72"
              y="72"
              width="256"
              height="256"
              rx="8"
              className={styles.geoStrokeSquare}
              transform="rotate(45 200 200)"
            />
          </svg>
        </div>

        <div className={`${styles.geoLayer} ${styles.geoTilt3d}`}>
          <div className={styles.geoTiltPlane}>
            <div className={styles.geoRing3d} />
          </div>
        </div>

        <div className={styles.geoOrbitDots}>
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className={styles.geoDotArm} style={{ '--i': i } as CSSProperties}>
              <span className={styles.geoDot} />
            </div>
          ))}
        </div>
      </div>

      <div className={styles.shimmerSweep} />
      <div className={styles.gridOverlay} />
      <div className={styles.vignette} />
    </div>
  );
}
