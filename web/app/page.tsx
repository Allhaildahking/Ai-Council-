const seats = [
  { name: "GPT", role: "Analyst", color: "#b8a4ff" },
  { name: "Claude", role: "Critic", color: "#e5a56d" },
  { name: "Gemini", role: "Researcher", color: "#7bb8ff" },
];
export default function Home() {
  return <main style={{maxWidth:1120,margin:"0 auto",padding:"42px 24px"}}>
    <header style={{display:"flex",justifyContent:"space-between",alignItems:"center",borderBottom:"1px solid #252831",paddingBottom:22}}>
      <div><div style={{fontSize:12,letterSpacing:3,color:"#a6a8b2"}}>MULTI-MODEL INTELLIGENCE</div><h1 style={{margin:"8px 0 0",fontSize:28}}>AI Council</h1></div>
      <span style={{border:"1px solid #343741",borderRadius:20,padding:"8px 12px",color:"#b8bbc5",fontSize:12}}>PROTOTYPE</span>
    </header>
    <section style={{display:"grid",gridTemplateColumns:"260px 1fr",gap:24,marginTop:32}}>
      <aside style={{background:"#111319",border:"1px solid #252831",borderRadius:14,padding:18}}>
        <h2 style={{fontSize:14,marginTop:0}}>Council seats</h2>
        {seats.map(s=><div key={s.name} style={{display:"flex",justifyContent:"space-between",padding:"14px 0",borderTop:"1px solid #252831"}}><strong style={{color:s.color}}>{s.name}</strong><span style={{color:"#858995",fontSize:12}}>{s.role}</span></div>)}
        <p style={{color:"#777d89",fontSize:12,lineHeight:1.6}}>Proposed seats only. Live provider status will appear here after connection.</p>
      </aside>
      <section style={{background:"#111319",border:"1px solid #252831",borderRadius:14,minHeight:520,display:"flex",flexDirection:"column"}}>
        <div style={{padding:20,borderBottom:"1px solid #252831"}}><div style={{color:"#8c929f",fontSize:12}}>NEW COUNCIL SESSION</div><h2 style={{marginBottom:4,fontSize:20}}>Bring multiple perspectives to one question.</h2><p style={{color:"#9297a3",fontSize:13}}>A shared transcript lets independent models respond to and challenge one another.</p></div>
        <div style={{flex:1,display:"grid",placeItems:"center",padding:32,textAlign:"center"}}><div><div style={{fontSize:34,marginBottom:12}}>◎</div><h3 style={{margin:0}}>The room is ready.</h3><p style={{color:"#858995",maxWidth:430,lineHeight:1.6,fontSize:13}}>Live discussion is not enabled yet. The next step is connecting real inference providers and the turn-taking engine. No simulated replies.</p></div></div>
        <div style={{padding:18,borderTop:"1px solid #252831"}}><textarea disabled placeholder="Model connections are being wired up…" rows={3} style={{width:"100%",resize:"vertical",background:"#0b0d12",color:"#777d89",border:"1px solid #303440",borderRadius:10,padding:14}}/><div style={{display:"flex",justifyContent:"space-between",marginTop:12,alignItems:"center"}}><span style={{color:"#777d89",fontSize:12}}>No API keys configured</span><button disabled style={{background:"#343741",color:"#969ba6",border:0,borderRadius:8,padding:"10px 16px"}}>Start council</button></div></div>
      </section>
    </section>
  </main>;
}
