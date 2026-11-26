"""Resolve public author-supplied download links without executing page scripts.
No credentials, captcha handling or access-control bypass. All redirects are restricted.
"""
import re, urllib.parse as U, urllib.request as R
from html.parser import HTMLParser

CFX={'forum.cfx.re','forum-cfx-re.akamaized.net','dzyhasb6k2lmu.cloudfront.net'}
GITHUB={'github.com','codeload.github.com','api.github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com','raw.githubusercontent.com'}
MEDIA={'mediafire.com','www.mediafire.com'}
DRIVE={'drive.google.com','drive.usercontent.google.com'}

def parsed(url):
 try:
  p=U.urlsplit(url)
  if p.scheme=='https' and p.hostname and not p.username and not p.password and p.port in (None,443):return p
 except (ValueError, TypeError):pass
 return None

def media_cdn(host):return bool(re.fullmatch(r'download\d*\.mediafire\.com',host or ''))
def allowed(url):
 p=parsed(url)
 return bool(p and (p.hostname in CFX|GITHUB|MEDIA|DRIVE or media_cdn(p.hostname)))

def repo_of(url):
 p=parsed(url)
 if not p or p.hostname!='github.com':return None
 m=re.fullmatch(r'/([\w.-]+/[\w.-]+)(?:/releases(?:/(?:latest|tag/[^/]+))?|/)?',p.path,re.ASCII)
 if m and all(x not in ('.','..') for x in m[1].split('/')):return m[1]
 return None

def drive_id(url):
 p=parsed(url)
 if not p or p.hostname not in DRIVE:return None
 m=re.match(r'/file/d/([A-Za-z0-9_-]+)(?:/|$)',p.path)
 ident=m[1] if m else U.parse_qs(p.query).get('id',[''])[0] if p.path in ('/uc','/download','/open') else ''
 return ident if re.fullmatch(r'[A-Za-z0-9_-]{10,200}',ident) else None

def media_page(url):
 p=parsed(url)
 return bool(p and p.hostname in MEDIA and re.match(r'^/file/[^/]+(?:/|$)',p.path))

def direct(url):
 p=parsed(url)
 if not p or not allowed(url):return False
 if p.hostname in MEDIA|DRIVE:return False
 if p.hostname=='github.com' and '/blob/' in p.path:return False
 return bool(p.path.lower().endswith('.zip') or (p.hostname in CFX and re.search(r'^/uploads/(?:short-url|default/)',p.path) and not U.unquote(p.path).rsplit('/',1)[-1].count('.')) or (p.hostname=='codeload.github.com' and '/zip/' in p.path))

def candidate(url):return direct(url) or bool(repo_of(url) or drive_id(url) or media_page(url) or github_raw_zip(url))

def github_raw_zip(url):
 p=parsed(url)
 if not p or p.hostname!='github.com':return None
 m=re.fullmatch(r'/([\w.-]+/[\w.-]+)/blob/(.+\.zip)',p.path,re.I|re.ASCII)
 return 'https://raw.githubusercontent.com/'+m[1]+'/'+m[2] if m else None

class RestrictedRedirect(R.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not allowed(newurl):raise ValueError('Redirección externa no compatible.')
  return super().redirect_request(req,fp,code,msg,headers,newurl)

def open_public(url,timeout=20):
 if not allowed(url):raise ValueError('Proveedor de descarga no compatible.')
 return R.build_opener(RestrictedRedirect()).open(R.Request(url,headers={'User-Agent':'Haven-Studio/0.14','Accept':'*/*'}),timeout=timeout)

class Anchors(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.fragments=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a' and a.get('href'):self.links.append(a)
  if tag=='include-fragment' and a.get('src'):self.fragments.append(a['src'])

def page(url):
 with open_public(url) as r:
  raw=r.read(3*1024*1024+1)
  if len(raw)>3*1024*1024:raise ValueError('Página de descarga demasiado grande.')
  parser=Anchors();parser.feed(raw.decode('utf-8','replace'));return parser

def resolve(url):
 if direct(url):return [url]
 raw=github_raw_zip(url)
 if raw:return [raw]
 if drive_id(url):return ['https://drive.google.com/uc?'+U.urlencode({'export':'download','id':drive_id(url)})]
 if media_page(url):
  for a in page(url).links:
   if a.get('id')=='downloadButton':
    u=U.urljoin(url,a['href']);p=parsed(u)
    if p and media_cdn(p.hostname):return [u]
 return []

def release_html(repo):
 """Use publicly linked release assets when unauthenticated API is unavailable."""
 base='https://github.com/'+repo; root=page(base+'/releases');out=[]
 def collect(p):
  for a in p.links:
   u=U.urljoin(base,a['href']);v=parsed(u)
   if v and v.hostname=='github.com' and v.path.casefold().startswith(('/'+repo+'/releases/download/').casefold()) and v.path.lower().endswith('.zip') and u not in out:out.append(u)
 collect(root)
 for raw in root.fragments[:8]:
  u=U.urljoin(base,raw);v=parsed(u)
  if v and v.hostname=='github.com' and v.path.casefold().startswith(('/'+repo+'/releases/expanded_assets/').casefold()):
   try:collect(page(u))
   except (OSError,ValueError):continue
 return out[:20]
