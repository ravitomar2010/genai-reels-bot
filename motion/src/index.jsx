import React from "react";
import {registerRoot, Composition, AbsoluteFill, Sequence, Audio, staticFile, useCurrentFrame, useVideoConfig,
  spring, interpolate, delayRender, continueRender, random} from 'remotion';
import '@fontsource/baloo-2/latin-700.css';
import '@fontsource/baloo-2/latin-800.css';
import '@fontsource/baloo-2/devanagari-700.css';
import '@fontsource/baloo-2/devanagari-800.css';
import {Robot} from './Robot.jsx';
import {Elephant} from './Elephant.jsx';

// Each channel sets its host and language once; every scene reads them here.
const Look = React.createContext({host: 'robot', lang: 'en'});
const Host = (props) => (React.useContext(Look).host === 'elephant' ? <Elephant {...props} /> : <Robot {...props} />);
// Hindi vowel signs sit above and below the letters, so its lines need more room.
const useLines = (tight) => (React.useContext(Look).lang === 'hi' ? Math.max(1.3, tight) : tight);

const fonts = delayRender('fonts');
Promise.all(['700 40px "Baloo 2"', '800 40px "Baloo 2"'].flatMap((f) => [document.fonts.load(f, 'A'), document.fonts.load(f, 'क')])).then(() => continueRender(fonts));

const INK = '#15203a', WHITE = '#fffdf7', RED = '#ff5a36', GOLD = '#ffd23f', GREEN = '#17a34a';
const GROUNDS = ['#ffc62b', '#7cd3f7', '#ff9d7a', '#b9e27c', '#cdb7ff'];
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
const usePop = (delay = 0, damping = 11) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig();
  return spring({frame: f - delay, fps, config: {damping, stiffness: 150}});
};
const fit = (text, big, room) => Math.round(Math.min(big, big * Math.sqrt(room / Math.max(room, text.length))));

const Ground = ({color, children}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: color, overflow: 'hidden', color: INK, fontFamily: '"Baloo 2"', fontWeight: 800}}>
      <svg width="1080" height="1920" style={{position: 'absolute'}}>
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <circle key={i} cx={random('x' + i) * 1080} cy={(random('y' + i) * 2100 + 2100 - f * (1.2 + i * 0.5)) % 2100 - 90}
            r={60 + random('r' + i) * 130} fill="#fff" opacity=".17" />
        ))}
        <path d="M0 1590q270-90 540 0t540 0v330H0z" fill="#0001" />
      </svg>
      {children}
    </AbsoluteFill>
  );
};

// Words land one by one, in time with the voice.
const Say = ({text, dur, top = 170, size = 104}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig();
  const words = text.split(/\s+/); const px = fit(text, size, 40); const lineHeight = useLines(1.08);
  const step = Math.min(9, (dur * fps * 0.75) / words.length);
  return (
    <div style={{position: 'absolute', top, left: 70, right: 70, fontSize: px, lineHeight, textAlign: 'center'}}>
      {words.map((w, i) => {
        const p = spring({frame: f - i * step, fps, config: {damping: 12, stiffness: 190}});
        return <span key={i} style={{display: 'inline-block', marginRight: '.24em', opacity: Math.min(1, p * 1.5), transform: `translateY(${(1 - p) * 60}px) rotate(${(1 - p) * -8}deg)`}}>{w}</span>;
      })}
    </div>
  );
};
const Card = ({children, style, turn = 0, color = WHITE}) => {
  const lineHeight = useLines(1.05);
  return <div style={{background: color, borderRadius: 48, boxShadow: '0 18px 0 #0002', display: 'grid', placeItems: 'center', textAlign: 'center',
    transform: `perspective(1400px) rotateY(${turn}deg)`, padding: '20px 34px', lineHeight, ...style}}>{children}</div>;
};

// Opening: the whole question is readable on the very first frame, because that frame is also the thumbnail.
const Quiz = ({question, options, dur, guess = 1.5}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig(); const lineHeight = useLines(1.03);
  const start = (dur - guess) * fps;
  const left = interpolate(f, [start, dur * fps - 4], [1, 0], clamp);
  return (
    <Ground color={GROUNDS[0]}>
      <div style={{position: 'absolute', top: 160, left: 60, right: 60, fontSize: fit(question, 118, 38), lineHeight, textAlign: 'center',
        transform: `scale(${1 + Math.sin(f / 9) * 0.012})`}}>{question}</div>
      <div style={{position: 'absolute', top: 700, left: 60, right: 60, display: 'grid', gap: 34}}>
        {options.map((o, i) => (
          <Card key={i} turn={Math.sin(f / 13 + i * 2) * 11} style={{minHeight: options.length > 2 ? 150 : 190, gridTemplateColumns: '120px 1fr', fontSize: fit(o, 74, 20)}}>
            <span style={{width: 104, height: 104, borderRadius: 52, background: [RED, '#2f6bff', '#8a4bff'][i], color: '#fff', fontSize: 66, display: 'grid', placeItems: 'center'}}>{'ABC'[i]}</span>
            <span>{o}</span>
          </Card>
        ))}
      </div>
      <div style={{position: 'absolute', left: 50, top: 1210}}><Host pose="think" size={400} /></div>
      <svg width="260" height="260" viewBox="-130 -130 260 260" style={{position: 'absolute', right: 130, top: 1370}}>
        <circle r="108" fill={WHITE} />
        <circle r="96" fill="none" stroke={RED} strokeWidth="22" strokeDasharray="603" strokeDashoffset={603 * (1 - left)} transform="rotate(-90)" strokeLinecap="round" />
        <text textAnchor="middle" y="44" fontSize="124" fill={INK}>?</text>
      </svg>
    </Ground>
  );
};
const Reveal = ({answer, text, dur}) => {
  const f = useCurrentFrame(); const p = usePop(0, 8);
  return (
    <Ground color={GROUNDS[3]}>
      {Array.from({length: 34}, (_, i) => (
        <div key={i} style={{position: 'absolute', left: random('c' + i) * 1040, top: -60 + f * (9 + random('s' + i) * 15) - random('d' + i) * 500, width: 26, height: 40,
          background: [RED, GOLD, '#2f6bff', '#8a4bff'][i % 4], transform: `rotate(${f * (4 + i % 7)}deg)`}} />
      ))}
      <Card color={GREEN} style={{position: 'absolute', top: 190, left: 80, right: 80, minHeight: 230, color: '#fff', fontSize: fit(answer, 108, 16), transform: `scale(${0.6 + p * 0.4}) rotate(${(1 - p) * -10}deg)`}}>
        <span>✓ {answer}</span>
      </Card>
      <Say text={text} dur={dur} top={520} size={92} />
      <div style={{position: 'absolute', left: 270, top: 1060}}><Host pose="cheer" size={540} /></div>
    </Ground>
  );
};
const BigNumber = ({value, label, dur}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig(); const p = usePop(4);
  const m = String(value).match(/^(\D*)([\d,]*\.?\d+)(.*)$/);
  let shown = String(value);
  if (m) {
    const n = parseFloat(m[2].replace(/,/g, '')); const places = (m[2].split('.')[1] || '').length;
    const now = n * interpolate(f, [4, Math.min(dur * 0.55, 1.5) * fps], [0, 1], {...clamp, easing: (x) => 1 - (1 - x) ** 3});
    shown = m[1] + now.toLocaleString('en-US', {minimumFractionDigits: places, maximumFractionDigits: places, useGrouping: m[2].includes(',')}) + m[3];
  }
  return (
    <>
      <Card style={{position: 'absolute', top: 680, left: 90, right: 90, height: 410, transform: `scale(${0.7 + p * 0.3})`}}>
        <div><div style={{fontSize: fit(String(value), 230, 6), lineHeight: 1.05, color: RED, fontVariantNumeric: 'tabular-nums'}}>{shown}</div>
          <div style={{fontSize: fit(label, 60, 26)}}>{label}</div></div>
      </Card>
      <div style={{position: 'absolute', left: 300, top: 1120}}><Host pose="point" size={480} /></div>
    </>
  );
};
const Flow = ({items, dur}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig();
  const go = interpolate(f, [10, dur * fps * 0.85], [0, items.length - 1], clamp);
  const y = (i) => 690 + i * 250;
  return (
    <>
      <div style={{position: 'absolute', left: 226, top: 760, width: 20, height: 250 * (items.length - 1), background: '#0002', borderRadius: 10}} />
      <div style={{position: 'absolute', left: 226, top: 760, width: 20, height: 250 * go, background: RED, borderRadius: 10}} />
      {items.map((x, i) => {
        const on = go >= i - 0.05;
        return <Card key={i} color={on ? WHITE : '#fff8'} turn={on ? 0 : 38}
          style={{position: 'absolute', top: y(i), left: 330, width: 660, height: 180, fontSize: fit(x, 72, 16)}}><span>{x}</span></Card>;
      })}
      <div style={{position: 'absolute', left: 96, top: 580 + go * 250}}><Host pose="carry" size={280} /></div>
    </>
  );
};
const Compare = ({before, after, dur}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig(); const flip = spring({frame: f - dur * fps * 0.42, fps, config: {damping: 13}});
  return (
    <>
      <Card color="#ffffff99" turn={-6} style={{position: 'absolute', top: 690, left: 90, width: 640, height: 230, fontSize: fit(before, 74, 18), opacity: 1 - flip * 0.45, transform: `scale(${1 - flip * 0.12})`}}>
        <span style={{textDecoration: flip > 0.5 ? `line-through ${RED} 10px` : 'none'}}>{before}</span></Card>
      <Card color={INK} turn={(1 - flip) * 90} style={{position: 'absolute', top: 960, left: 90, width: 900, height: 270, color: '#fff', fontSize: fit(after, 92, 18)}}><span>{after}</span></Card>
      <div style={{position: 'absolute', left: 620, top: 1230}}><Host pose={flip > 0.5 ? 'cheer' : 'think'} size={390} /></div>
    </>
  );
};
const ICONS = {
  phone: <><rect x="50" y="10" width="100" height="180" rx="20" fill={INK} /><rect x="60" y="30" width="80" height="130" rx="6" fill="#7cd3f7" /><circle cx="100" cy="175" r="7" fill="#fff" /></>,
  shield: <><path d="M100 10l75 26v60c0 52-36 80-75 96-39-16-75-44-75-96V36z" fill="#2f6bff" /><path d="M66 100l24 26 46-52" stroke="#fff" strokeWidth="17" fill="none" strokeLinecap="round" strokeLinejoin="round" /></>,
  chart: <><rect x="20" y="110" width="40" height="75" rx="8" fill="#2f6bff" /><rect x="80" y="70" width="40" height="115" rx="8" fill={GOLD} /><rect x="140" y="20" width="40" height="165" rx="8" fill={RED} /></>,
  code: <><rect x="8" y="30" width="184" height="140" rx="20" fill={INK} /><path d="M66 74L40 100l26 26M134 74l26 26-26 26M112 64l-24 72" stroke={GOLD} strokeWidth="13" fill="none" strokeLinecap="round" strokeLinejoin="round" /></>,
  chat: <><path d="M30 20h140a22 22 0 0 1 22 22v76a22 22 0 0 1-22 22H92l-44 42v-42H30a22 22 0 0 1-22-22V42a22 22 0 0 1 22-22z" fill="#8a4bff" />{[60, 100, 140].map((x) => <circle key={x} cx={x} cy="80" r="12" fill="#fff" />)}</>,
  money: <><circle cx="100" cy="100" r="88" fill={GOLD} /><circle cx="100" cy="100" r="68" fill="none" stroke="#c98a00" strokeWidth="9" /><path d="M74 66h54M74 90h54M84 66c50 0 50 48 0 48h-8l44 34" stroke="#8a5a00" strokeWidth="11" fill="none" strokeLinecap="round" strokeLinejoin="round" /></>,
  clock: <><circle cx="100" cy="100" r="88" fill={WHITE} stroke={INK} strokeWidth="15" /><path d="M100 48v54l36 22" stroke={RED} strokeWidth="14" fill="none" strokeLinecap="round" /></>,
  globe: <><circle cx="100" cy="100" r="86" fill="#2f6bff" /><path d="M14 100h172M100 14c-54 52-54 120 0 172M100 14c54 52 54 120 0 172" stroke="#fff" strokeWidth="9" fill="none" /></>,
  lock: <><path d="M60 92V62a40 40 0 0 1 80 0v30" stroke={INK} strokeWidth="19" fill="none" /><rect x="30" y="88" width="140" height="100" rx="20" fill={GOLD} /><circle cx="100" cy="132" r="15" fill={INK} /></>,
  leaf: <><path d="M24 176C10 70 80 16 184 16c4 106-46 170-140 146z" fill={GREEN} /><path d="M24 188C56 128 96 88 140 62" stroke="#0b6b2e" strokeWidth="11" fill="none" strokeLinecap="round" /></>,
  paw: <><ellipse cx="100" cy="136" rx="52" ry="44" fill={INK} />{[[36, 86], [76, 46], [124, 46], [164, 86]].map(([x, y]) => <ellipse key={x} cx={x} cy={y} rx="20" ry="27" fill={INK} />)}</>,
  rocket: <><path d="M100 4c44 40 48 92 34 142H66C52 96 56 44 100 4z" fill={WHITE} stroke={INK} strokeWidth="9" /><circle cx="100" cy="76" r="19" fill="#2f6bff" /><path d="M64 100l-34 52 38-6zM136 100l34 52-38-6z" fill={RED} /><path d="M80 154h40l-20 42z" fill={GOLD} /></>,
  book: <><path d="M100 46C76 26 40 24 12 32v134c30-8 64-4 88 14z" fill="#2f6bff" /><path d="M100 46c24-20 60-22 88-14v134c-30-8-64-4-88 14z" fill="#7cd3f7" /><path d="M100 46v134" stroke={INK} strokeWidth="8" /></>,
  sun: <><g stroke={RED} strokeWidth="14" strokeLinecap="round">{[0, 45, 90, 135, 180, 225, 270, 315].map((a) => <path key={a} d="M100 12v24" transform={`rotate(${a} 100 100)`} />)}</g><circle cx="100" cy="100" r="50" fill={GOLD} /></>,
  water: <><path d="M100 8c44 58 66 88 66 120a66 66 0 0 1-132 0c0-32 22-62 66-120z" fill="#2f6bff" /><path d="M62 128a38 38 0 0 0 30 38" stroke="#fff" strokeWidth="12" fill="none" strokeLinecap="round" /></>,
  heart: <path d="M100 184C20 126 4 90 12 58c10-42 66-50 88-10 22-40 78-32 88 10 8 32-8 68-88 126z" fill={RED} />,
  star: <path d="M100 8l28 60 66 8-49 45 13 65-58-32-58 32 13-65L6 76l66-8z" fill={GOLD} stroke="#c98a00" strokeWidth="7" strokeLinejoin="round" />,
  people: <><circle cx="60" cy="66" r="28" fill="#8a4bff" /><path d="M10 176a50 60 0 0 1 100 0z" fill="#8a4bff" /><circle cx="140" cy="56" r="32" fill={RED} /><path d="M84 184a56 74 0 0 1 112 0z" fill={RED} /></>,
  monument: <><path d="M100 10L30 70h140z" fill={RED} /><rect x="22" y="70" width="156" height="18" rx="5" fill={INK} />{[36, 74, 112, 150].map((x) => <rect key={x} x={x - 8} y="92" width="24" height="70" fill={GOLD} />)}<rect x="12" y="164" width="176" height="24" rx="6" fill={INK} /></>,
  bolt: <path d="M118 6L34 112h54L76 194l90-110h-56z" fill={RED} />,
};
const Icon = ({icon}) => {
  const f = useCurrentFrame(); const p = usePop(5, 8);
  return (
    <>
      <svg viewBox="0 0 200 200" width="480" style={{position: 'absolute', top: 660, left: 520, overflow: 'visible', transform: `scale(${p}) rotate(${Math.sin(f / 10) * 7}deg)`}}>{ICONS[icon] || ICONS.bolt}</svg>
      <div style={{position: 'absolute', left: 70, top: 960}}><Host pose="point" size={560} /></div>
    </>
  );
};
const Point = ({text, visual = {}, dur, n = 0}) => (
  <Ground color={GROUNDS[(n + 1) % GROUNDS.length]}>
    <Say text={text} dur={dur} />
    {visual.type === 'number' ? <BigNumber {...visual} dur={dur} />
      : visual.type === 'flow' ? <Flow {...visual} dur={dur} />
      : visual.type === 'compare' ? <Compare {...visual} dur={dur} />
      : <Icon icon={visual.icon} />}
  </Ground>
);
const Cta = ({text, dur}) => (
  <Ground color={GROUNDS[0]}><Say text={text} dur={dur} size={120} top={260} />
    <div style={{position: 'absolute', left: 250, top: 800}}><Host pose="wave" size={580} /></div></Ground>
);
const KINDS = {quiz: Quiz, reveal: Reveal, point: Point, cta: Cta};

const Reel = ({scenes, audio, music, handle, source, sourceWord = 'Source', host = 'robot', lang = 'en'}) => {
  const f = useCurrentFrame(); const {fps, durationInFrames} = useVideoConfig();
  let at = 0;
  return (
    <Look.Provider value={{host, lang}}><AbsoluteFill style={{background: GROUNDS[0]}}>
      {scenes.map((s, i) => {
        const from = Math.round(at * fps); at += s.dur; const Kind = KINDS[s.kind];
        return <Sequence key={i} from={from} durationInFrames={Math.round(at * fps) - from}><Kind {...s} n={i} /></Sequence>;
      })}
      <div style={{position: 'absolute', left: 0, top: 0, height: 16, width: `${(f / durationInFrames) * 100}%`, background: RED}} />
      <div style={{position: 'absolute', top: 62, left: 0, right: 0, textAlign: 'center', fontFamily: '"Baloo 2"', fontWeight: 700, fontSize: 36, color: INK}}>
        {handle}{source ? ` · ${sourceWord}: ${source}` : ''}
      </div>
      {audio ? <Audio src={staticFile(audio)} /> : null}
      {music ? <Audio src={staticFile(music)} volume={0.12} loop /> : null}
    </AbsoluteFill></Look.Provider>
  );
};

registerRoot(() => (
  <Composition id="Reel" component={Reel} width={1080} height={1920} fps={30} durationInFrames={300}
    defaultProps={{scenes: [{kind: 'cta', text: 'Save this for later', dur: 3}], handle: '@agentwave.ai'}}
    calculateMetadata={({props}) => ({durationInFrames: Math.round(props.scenes.reduce((a, s) => a + s.dur, 0) * 30)})} />
));
