import React from "react";
import {useCurrentFrame, useVideoConfig, spring, interpolate} from 'remotion';

// The host: an original cartoon robot. Every pose moves on every frame.
export const Robot = ({pose = 'think', size = 520, body = '#1fb6a6', dark = '#128074'}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const land = spring({frame: f, fps, config: {damping: 9, stiffness: 120}});
  const bob = Math.sin(t * 5) * (pose === 'cheer' ? 26 : 9);
  const blink = f % 78 > 73 ? 0.12 : 1;
  const wave = Math.sin(t * 11) * 18;
  const arms = {
    think: [28, -118 + Math.sin(t * 3) * 5],
    cheer: [150 + wave, -150 - wave],
    point: [22, -96 + Math.sin(t * 6) * 7],
    wave: [24, -150 + wave],
    carry: [-62, 62],
  }[pose];
  const look = pose === 'point' ? 9 : pose === 'think' ? Math.sin(t * 1.6) * 9 : 0;
  const tilt = pose === 'think' ? Math.sin(t * 1.6) * 5 : Math.sin(t * 4) * 3;
  const arm = (x, angle, hand) => (
    <g transform={`translate(${x} 300) rotate(${angle})`}>
      <rect x="-15" y="-6" width="30" height="96" rx="15" fill={dark} />
      <circle cx="0" cy="98" r="24" fill="#ffd23f" />
      {hand ? <rect x="-8" y="104" width="16" height="40" rx="8" fill="#ffd23f" /> : null}
    </g>
  );
  return (
    <svg viewBox="0 0 400 520" width={size} height={size * 1.3}
      style={{overflow: 'visible', transform: `translateY(${-bob}px) scale(${interpolate(land, [0, 1], [0.86, 1])})`}}>
      <ellipse cx="200" cy={500 + bob * 0.6} rx={120 - bob} ry="16" fill="#0003" />
      <rect x="138" y="400" width="42" height="86" rx="18" fill={dark} />
      <rect x="220" y="400" width="42" height="86" rx="18" fill={dark} />
      <rect x="120" y="466" width="72" height="32" rx="16" fill="#23304d" />
      <rect x="208" y="466" width="72" height="32" rx="16" fill="#23304d" />
      {arm(102, arms[0])}
      <rect x="104" y="266" width="192" height="156" rx="46" fill={body} />
      <path d="M200 266h50a46 46 0 0 1 46 46v64a46 46 0 0 1-46 46h-50z" fill={dark} opacity=".45" />
      <circle cx="200" cy="344" r="34" fill="#fff" />
      <circle cx="200" cy="344" r={18 + Math.sin(t * 7) * 5} fill="#ff5a36" />
      {arm(298, arms[1], pose === 'point')}
      <g transform={`rotate(${tilt} 200 250)`}>
        <rect x="193" y="22" width="14" height="52" rx="7" fill="#23304d" />
        <circle cx="200" cy="22" r={17 + Math.sin(t * 9) * 3} fill="#ff5a36" />
        <rect x="42" y="132" width="34" height="74" rx="15" fill="#23304d" />
        <rect x="324" y="132" width="34" height="74" rx="15" fill="#23304d" />
        <rect x="64" y="66" width="272" height="200" rx="66" fill={body} />
        <path d="M200 66h70a66 66 0 0 1 66 66v68a66 66 0 0 1-66 66h-70z" fill={dark} opacity=".4" />
        <rect x="92" y="98" width="216" height="134" rx="46" fill="#15203a" />
        {[150, 250].map((x) => (
          <g key={x} transform={`translate(${x + look} 156) scale(1 ${blink})`}>
            <circle r="26" fill="#fff" /><circle cx={look / 2} cy="3" r="13" fill="#15203a" />
          </g>
        ))}
        {pose === 'cheer' || pose === 'wave'
          ? <path d="M168 194q32 36 64 0z" fill="#ffd23f" />
          : <path d={pose === 'think' ? 'M180 206q20-10 40 0' : 'M172 200q28 20 56 0'} stroke="#ffd23f" strokeWidth="9" fill="none" strokeLinecap="round" />}
      </g>
    </svg>
  );
};
