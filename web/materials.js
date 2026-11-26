'use strict';
const HavenMaterials=(()=>{
 const key=s=>String(s||'').trim().toLowerCase().replace(/\\/g,'/').split('/').pop().replace(/\.dds$/,'');
 function hash(s){let h=0;for(let c of new TextEncoder().encode(key(s))){h=(h+c)>>>0;h=(h+(h<<10))>>>0;h^=h>>>6}h=(h+(h<<3))>>>0;h^=h>>>11;return 'hash_'+((h+(h<<15))>>>0).toString(16).padStart(8,'0')}
 const family=s=>key(s).match(/^(.*(?:_sign|_livery|_liv))_?\d+$/)?.[1];
 const match=(a,b)=>{a=key(a);b=key(b);return !!(a&&b&&(a===b||a===hash(b)||b===hash(a)||(family(a)&&family(a)===family(b))))};
 const livery=t=>/(?:^|[_-])(?:sign|livery|liv)(?:[_-]?\d+)?$/i.test(key(t));
 const paint=g=>/^vehicle_paint/i.test(key(g.shader));
 const isLivery=(g,t)=>/livery|decal/i.test(t.parameter)||(/^vehicle_paint(?:3|4|6|7)(?:[_.]|$)/i.test(key(g.shader))&&/^diffusesampler[23]$/i.test(t.parameter));
 const expandableBlank=groups=>groups.some(g=>paint(g)&&g.textures.some(t=>(key(t.texture)==='blank'||key(t.texture)===hash('blank'))&&isLivery(g,t)&&!!channel(g,t)));
 function role(g,t){const p=key(t.parameter);if(isLivery(g,t))return 'livery';if(/^(diffusesampler|albedo(?:sampler)?|basecolor(?:sampler)?|platebgsampler|diffuse|colorsampler)$/.test(p))return 'color';if(/spec/.test(p))return 'specular';if(/normal|bump/.test(p))return 'normal';if(/dirt/.test(p))return 'dirt';return 'other'}
 function channel(g,t){let p=key(t.parameter),s=key(g.shader);let c=(isLivery(g,t)&&paint(g)||(/^vehicle_paint[34](?:[_.]|$)/.test(s)&&/spec/.test(p))||(/dirt/.test(p)&&/^vehicle_(?:paint1|mesh|vehglass)/.test(s)))?'TexCoord1':'TexCoord0';if(g.uvs[c])return c;return Object.keys(g.uvs)[0]||null}
 function slot(g,name){let hits=g.textures.filter(t=>match(t.texture,name));return hits.find(t=>role(g,t)==='livery')||hits.find(t=>role(g,t)==='color')||hits[0]||null}
 function binding(g,name,override='auto'){let t=slot(g,name);if(!t)return null;let c=override==='auto'?channel(g,t):override;return g.uvs[c]?{slot:t,channel:c,role:role(g,t)}:null}
 function rank(groups,name){let matches=groups.map(g=>binding(g,name)).filter(Boolean);if(!matches.length)return 0;if(matches.some(b=>b.role==='livery'))return 300;if(matches.some(b=>b.role==='color'))return 200;return 100}
 function slots(g){return Object.fromEntries(['color','livery','normal','specular'].map(r=>[r,g.textures.find(t=>role(g,t)===r)]))}
 return {key,match,channel,slot,binding,rank,livery,paint,role,slots,expandableBlank};
})();
if(typeof module!=='undefined')module.exports=HavenMaterials;
