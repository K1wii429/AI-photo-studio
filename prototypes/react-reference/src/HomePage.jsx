import {useEffect,useRef,useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowUpRight,ArrowDown,ArrowRight,Play,Pause,Layers,SlidersHorizontal,ScanLine,Download,UploadCloud,LayoutGrid,Image as ImageIcon} from 'lucide-react';
import './reference-home.css';
import {createCarousel} from '../lib/heroCarousel.js';
const shots=['/images/hero-reference.png','/images/portrait-reference.png','/images/graduation-reference.png'];
const styles=[['professional','/images/professional-reference.png','职业形象','展现专业，自信的你',2],['portrait','/images/portrait-reference.png','自然写真','记录自然、真实的你',1],['graduation','/images/graduation-reference.png','毕业纪念','定格青春，珍藏此刻',4],['idphoto','/images/hero-reference.png','证件照与头像','简洁专业，适配多种场景',3]];
export default function HomePage(){
 const carousel=useRef(null),video=useRef(null),[playing,setPlaying]=useState(true),[available,setAvailable]=useState(false),[slide,setSlide]=useState(0),[split,setSplit]=useState(50);
 useEffect(()=>{
 const media=window.matchMedia('(prefers-reduced-motion: reduce)');
 const apply=index=>{setSlide(index);if(index!==0||media.matches){video.current?.pause();setPlaying(false)}else video.current?.play().then(()=>setPlaying(true)).catch(()=>setPlaying(false))};
 let current=0;
 const setup=()=>{carousel.current?.dispose();carousel.current=createCarousel({count:shots.length,auto:!media.matches,onChange:index=>{current=index;apply(index)}});carousel.current.select(current);carousel.current.start()};
 const visibility=()=>document.hidden?carousel.current?.pause():carousel.current?.resume();
 setup();media.addEventListener('change',setup);document.addEventListener('visibilitychange',visibility);
 return()=>{carousel.current?.dispose();media.removeEventListener('change',setup);document.removeEventListener('visibilitychange',visibility)};
 },[]);
 function toggle(){if(playing){video.current?.pause();setPlaying(false)}else video.current?.play().then(()=>setPlaying(true)).catch(()=>setPlaying(false))}
 function explore(e){e.preventDefault();document.getElementById('about').scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})}
 return <main className="landing reference-landing">
  <section className={"cinematic-hero "+(slide>0?"portrait-slide":"")} onFocus={()=>carousel.current?.pause()} onBlur={()=>carousel.current?.resume()}>
   {slide>0&&<img className="hero-atmosphere" src={shots[slide]} alt=""/>}
   <img className="hero-still" src={shots[slide]} alt="自然真实的摄影肖像"/>
   <video ref={video} className={'hero-video '+(slide!==0?'inactive':'')} src="/images/hero-reference-motion.mp4" poster={shots[0]} autoPlay muted loop playsInline preload="metadata" aria-label="摄影肖像缓慢运镜背景" onCanPlay={()=>setAvailable(true)} onError={()=>setAvailable(false)}/>
   <div className="hero-vignette"/>
   <div className="hero-copy"><div className="hero-label">AI PORTRAIT STUDIO</div><h1>把真实的你，<br/>拍成更多可能。</h1><p>证件照、职业照、写真与毕业照，从一张照片开始。</p><div className="hero-buttons"><Link className="button primary" to="/studio">开始创作 <ArrowUpRight size={19}/></Link><Link className="hero-text-link" to="/styles">探索风格 <ArrowUpRight size={16}/></Link></div></div>
   <div className="hero-bottom"><div className="hero-pagination" onMouseEnter={()=>carousel.current?.pause()} onMouseLeave={()=>carousel.current?.resume()}><span>0{slide+1}<em> / 03</em></span><div>{shots.map((_,i)=><button key={i} aria-label={'查看首页影像'+(i+1)} aria-pressed={slide===i} onClick={()=>carousel.current?.select(i)}/>)}</div></div><a className="explore-down" href="#about" onClick={explore}>向下探索<ArrowDown size={16}/></a>{available&&slide===0&&<button className="video-toggle" aria-label={playing?'暂停背景视频':'播放背景视频'} onClick={toggle}>{playing?<Pause size={16}/>:<Play size={16}/>}</button>}</div>
  </section>
  <section id="about" className="brand-story content-width"><div className="story-visual"><img src="/images/portrait-reference.png" alt="暖光自然肖像作品"/></div><div className="story-copy"><span className="section-overline"><b>01</b> / ABOUT THE STUDIO</span><h2>一张照片，开启你的影像可能。</h2><h3>为真实的你，探索不同的表达。</h3><p>AI照相馆，基于先进的图像生成技术，<br/>让一张普通的照片，也能拥有多种风格与场景，<br/>发现不一样的你。</p><div className="story-process">{[[UploadCloud,'上传照片','只需一张清晰的照片','开启创作'],[LayoutGrid,'选择风格','从多种风格中','找到你喜欢的'],[ImageIcon,'生成与保存','比较并选出喜欢的作品','下载保存']].map(([Icon,title,line,sub],i)=><div key={title}><span className="process-number">0{i+1}</span><div className="process-icon"><Icon size={24}/></div><h4>{title}</h4><p>{line}<br/>{sub}</p>{i<2&&<ArrowRight className="process-arrow" size={21}/>}</div>)}</div></div></section>
  <section className="featured content-width"><div className="editorial-heading"><div><span className="section-overline"><b>02</b> / SELECTED STYLES</span><h2>为每一种身份，找到你的风格。</h2></div><Link to="/styles" className="text-link">探索全部风格<ArrowUpRight size={16}/></Link></div><div className="reference-style-grid">{styles.map(([key,img,title,copy,template])=><Link key={key} to={'/studio?category='+key} className={'feature-photo style-'+key}><img src={img} alt={title+'摄影样张'}/><div className="photo-shade"/><div className="style-caption"><h3>{title}</h3><p>{copy}</p></div><span className="photo-arrow"><ArrowRight size={18}/></span></Link>)}</div></section>
  <section className="reference-tools content-width"><span className="section-overline"><b>03</b> / CREATIVE TOOLS</span><h2>让创作，更简单。</h2><div className="reference-tool-grid">
   <Link to="/studio" className="tool-card"><div className="tool-title"><Layers size={29}/><h3>多方案探索</h3></div><p>从一张照片，开始不同创作，<br/>发现更多可能。</p><div className="tool-demo variants-demo">{shots.map((img,i)=><img key={img} src={img} alt={'创作方案示意'+(i+1)}/>)}<span className="photo-arrow"><ArrowUpRight size={14}/></span></div></Link>
   <article className="tool-card"><div className="tool-title"><ScanLine size={29}/><h3>前后对比</h3></div><p>左右滑动，直观看到变化，<br/>选择最喜欢的效果。</p><div className="tool-demo comparison-demo"><img src="/images/portrait-reference.png" alt="调色后的照片示意"/><div style={{clipPath:`inset(0 ${100-split}% 0 0)`}}><img src="/images/portrait-reference.png" alt="原始照片示意"/></div><span className="demo-split" style={{left:split+'%'}}>‹ ›</span><input type="range" min="5" max="95" value={split} onChange={e=>setSplit(Number(e.target.value))} aria-label="首页照片前后对比分界"/></div></article>
   <Link to="/works" className="tool-card"><div className="tool-title"><SlidersHorizontal size={29}/><h3>细节微调</h3></div><p>色彩、光影与构图，亲手掌握，<br/>让效果更符合你的期待。</p><div className="tool-demo adjustment-demo"><img src="/images/hero-reference.png" alt="细节调色示意"/><div className="mini-adjustments">{['亮度','对比度','暖色','清晰度'].map((t,i)=><div key={t}><span>{t}</span><i><b style={{left:[48,60,33,43][i]+'%'}}/></i></div>)}</div><span className="photo-arrow"><ArrowUpRight size={14}/></span></div></Link>
   <Link to="/works" className="tool-card"><div className="tool-title"><Download size={29}/><h3>高清保存</h3></div><p>下载照片与带水印分享图，<br/>保留每一份惊喜。</p><div className="tool-demo save-demo"><img src="/images/professional-reference.png" alt="高清保存示意"/><span className="hd-tag">HD</span><span className="photo-arrow"><ArrowUpRight size={14}/></span></div></Link>
  </div></section>
  <section className="contact-finale"><img src="/images/closing-reference.png" alt="暖光男性侧面摄影肖像"/><div className="contact-scrim"/><div className="contact-content content-width"><h2>下一张代表作，<br/>从这里开始。</h2><p>用 AI 的方式，记录更真实、也更多面的你。</p><div><Link to="/studio" className="button primary">开始创作 <ArrowUpRight size={19}/></Link><Link to="/help" className="hero-text-link">联系我们 <ArrowRight size={17}/></Link></div></div></section>
 </main>
}
