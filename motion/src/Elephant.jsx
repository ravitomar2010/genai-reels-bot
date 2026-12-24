import React from "react";
import {useCurrentFrame, useVideoConfig, spring, interpolate} from 'remotion';

// The Hindi channel's host: an original young elephant in a marigold scarf. Same poses as the robot.
export const Elephant = ({pose = 'think', size = 520}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const land = spring({frame: f, fps, config: {damping: 9, stiffness: 120}});
  const bob = Math.sin(t * 5) * (pose === 'cheer' ? 26 : 9);
  const blink = f % 82 > 77 ? 0.12 : 1;
  const flap = Math.sin(t * (pose === 'cheer' ? 12 : 4)) * (pose === 'cheer' ? 12 : 6);
  const happy = pose === 'cheer' || pose === 'wave';
  const tilt = pose === 'think' ? Math.sin(t * 1.6) * 5 : Math.sin(t * 4) * 3;
  const look = pose === 'point' ? 7 : pose === 'think' ? Math.sin(t * 1.6) * 7 : 0;
  const skin = '#7f93b8', shade = '#64799f', pink = '#f3a7a0';
  const arms = {think: [24, -128 + Math.sin(t * 3) * 5], cheer: [148 + flap, -148 - flap], point: [22, -98 + Math.sin(t * 6) * 7],
    wave: [24, -148 + Math.sin(t * 11) * 18], carry: [-62, 62]}[pose];
  const arm = (x, angle) => (
    <g transform={`translate(${x} 316) rotate(${angle})`}>
      <rect x="-22" y="-10" width="44" height="106" rx="22" fill={shade} />
      <path d="M-14 88a14 14 0 0 0 28 0z" fill="#fff3dc" />
    </g>
  );
  const ear = (side) => (
    <g transform={`translate(${200 + side * 92} 150) rotate(${side * flap}) scale(${side} 1)`}>
      <path d="M-10-66c70-46 128 4 118 74s-76 86-122 34z" fill={shade} />
      <path d="M2-42c46-26 80 8 74 52s-46 52-76 20z" fill={pink} />
    </g>
  );
  // The trunk lifts when he is happy and sways when he is not.
  const sway = Math.sin(t * 3) * 14;
  const trunk = happy ? `M200 176C196 262 250 292 292 ${244 - sway}` : `M200 176C194 240 ${188 + sway} 268 ${212 + sway} 304`;
  return (
    <svg viewBox="0 0 400 520" width={size} height={size * 1.3}
      style={{overflow: 'visible', transform: `translateY(${-bob}px) scale(${interpolate(land, [0, 1], [0.86, 1])})`}}>
      <ellipse cx="200" cy={502 + bob * 0.6} rx={126 - bob} ry="16" fill="#0003" />
      {[126, 212].map((x) => <g key={x}><rect x={x} y="396" width="62" height="100" rx="26" fill={shade} />
        <path d={`M${x + 8} 494a9 9 0 0 1 16 0M${x + 24} 494a9 9 0 0 1 16 0M${x + 40} 494a9 9 0 0 1 16 0`} fill="#fff3dc" /></g>)}
      {arm(108, arms[0])}
      <rect x="98" y="258" width="204" height="180" rx="78" fill={skin} />
      <ellipse cx="200" cy="366" rx="62" ry="58" fill="#a9b8d3" />
      {arm(292, arms[1])}
      <g transform={`rotate(${tilt} 200 250)`}>
        {ear(-1)}{ear(1)}
        <path d="M200 40c74 0 106 48 102 108s-42 108-102 108-98-48-102-108S126 40 200 40z" fill={skin} />
        <path d="M186 44q14-26 30-4" stroke={shade} strokeWidth="9" fill="none" strokeLinecap="round" />
        {[156, 244].map((x) => (
          <g key={x} transform={`translate(${x + look} 142) scale(1 ${blink})`}>
            <circle r="24" fill="#fff" /><circle cx={look / 2} cy="3" r="13" fill="#15203a" /><circle cx={look / 2 + 5} cy="-3" r="4" fill="#fff" />
          </g>
        ))}
        {[122, 278].map((x) => <circle key={x} cx={x} cy="190" r="17" fill={pink} opacity=".75" />)}
        {happy ? <path d="M166 214q-2 26 22 26" stroke="#15203a" strokeWidth="8" fill="none" strokeLinecap="round" /> : null}
        <path d={trunk} stroke={shade} strokeWidth="58" fill="none" strokeLinecap="round" />
        <path d={trunk} stroke={skin} strokeWidth="46" fill="none" strokeLinecap="round" />
        <path d="M178 206h42M180 226h38" stroke={shade} strokeWidth="6" strokeLinecap="round" />
      </g>
      <path d="M118 270q82 44 164 0l8 26q-90 48-180 0z" fill="#ff8a1f" />
      <path d="M146 298l-22 66 26-8 18 20 14-66z" fill="#f26a00" />
    </svg>
  );
};
