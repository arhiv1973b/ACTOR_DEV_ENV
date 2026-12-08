this.gbar_=this.gbar_||{};(function(_){var window=this;
try{
/*

 Copyright Google LLC
 SPDX-License-Identifier: Apache-2.0

*/
var Ed=function(a){return new _.Dd(b=>b.substr(0,a.length+1).toLowerCase()===a+":")};_.Fd=globalThis.trustedTypes;_.Gd=class{constructor(a){this.j=a}toString(){return this.j}};_.Hd=new _.Gd("about:invalid#zClosurez");_.Dd=class{constructor(a){this.Dh=a}};_.Id=[Ed("data"),Ed("http"),Ed("https"),Ed("mailto"),Ed("ftp"),new _.Dd(a=>/^[^:]*([/?#]|$)/.test(a))];_.Jd=class{constructor(a){this.j=a}toString(){return this.j+""}};_.Kd=new _.Jd(_.Fd?_.Fd.emptyHTML:"");
}catch(e){_._DumpException(e)}
try{
var Md,Vd,Ld,Nd;Md=function(){var a=null;if(!Ld)return a;try{let b=c=>c;a=Ld.createPolicy("ogb-qtm#html",{createHTML:b,createScript:b,createScriptURL:b})}catch(b){}return a};_.Od=function(){Nd===void 0&&(Nd=Md());return Nd};_.Qd=function(a){var b=_.Od();a=b?b.createScriptURL(a):a;return new _.Pd(a)};_.Rd=function(a){if(a instanceof _.Pd)return a.j;throw Error("y");};_.Sd=function(a,b){a.src=_.Rd(b).toString()};
_.Td=function(a,b=document){var c,d=(c=b.querySelector)==null?void 0:c.call(b,`${a}[nonce]`);return d==null?"":d.nonce||d.getAttribute("nonce")||""};_.Ud=function(a,...b){if(b.length===0)return _.Qd(a[0]);var c=a[0];for(let d=0;d<b.length;d++)c+=encodeURIComponent(b[d])+a[d+1];return _.Qd(c)};Vd=class extends _.P{constructor(a){super(a)}Ub(a){return _.N(this,24,a)}};_.Wd=function(){return _.G(_.bd,Vd,1)};Ld=_.Fd;_.Pd=class{constructor(a){this.j=a}toString(){return this.j+""}};
}catch(e){_._DumpException(e)}
try{
_.Xd=function(a){var b=a.length;if(b>0){let c=Array(b);for(let d=0;d<b;d++)c[d]=a[d];return c}return[]};
}catch(e){_._DumpException(e)}
try{
_.Yd=function(a){if(a==null)return a;if(typeof a==="string"&&a)a=+a;else if(typeof a!=="number")return;return(0,_.Ja)(a)?a|0:void 0};_.Zd=function(a,b){return a.lastIndexOf(b,0)==0};
}catch(e){_._DumpException(e)}
try{
var $d;$d=class extends _.jd{};_.ae=function(a,b){if(b in a.j)return a.j[b];throw new $d;};_.be=function(a){return _.ae(_.gd.j(),a)};
}catch(e){_._DumpException(e)}
try{
var ie,de;_.ce=function(a){if(a instanceof _.Gd)return a.j;throw Error("y");};_.ee=function(a){if(de.test(a))return a};_.fe=function(a){return a instanceof _.Gd?_.ce(a):_.ee(a)};_.R=function(a,b,c){return _.Ia(_.Hc(a,b,c,_.Gc))};_.ge=function(a,b){return _.Yd(_.Hc(a,b,void 0,_.Gc))};_.he=function(a){var b=_.Ga(a);return b=="array"||b=="object"&&typeof a.length=="number"};de=/^\s*(?!javascript:)(?:[\w+.-]+:|[^:/?#]*(?:[/?#]|$))/i;var pe,te,je;_.le=function(a){return a?new je(_.ke(a)):ie||(ie=new je)};_.me=function(a,b){return typeof b==="string"?a.getElementById(b):b};_.ne=function(a,b){return(b||document).getElementsByTagName(String(a))};_.T=function(a,b){var c=b||document;c.getElementsByClassName?a=c.getElementsByClassName(a)[0]:(c=document,a=a?(b||c).querySelector(a?"."+a:""):_.oe(c,"*",a,b)[0]||null);return a||null};
_.oe=function(a,b,c,d){a=d||a;return(b=b&&b!="*"?String(b).toUpperCase():"")||c?a.querySelectorAll(b+(c?"."+c:"")):a.getElementsByTagName("*")};_.qe=function(a,b){_.wb(b,function(c,d){d=="style"?a.style.cssText=c:d=="class"?a.className=c:d=="for"?a.htmlFor=c:pe.hasOwnProperty(d)?a.setAttribute(pe[d],c):_.Zd(d,"aria-")||_.Zd(d,"data-")?a.setAttribute(d,c):a[d]=c})};
pe={cellpadding:"cellPadding",cellspacing:"cellSpacing",colspan:"colSpan",frameborder:"frameBorder",height:"height",maxlength:"maxLength",nonce:"nonce",role:"role",rowspan:"rowSpan",type:"type",usemap:"useMap",valign:"vAlign",width:"width"};_.re=function(a){return a?a.defaultView:window};_.ue=function(a,b){var c=b[1],d=_.se(a,String(b[0]));c&&(typeof c==="string"?d.className=c:Array.isArray(c)?d.className=c.join(" "):_.qe(d,c));b.length>2&&te(a,d,b,2);return d};
te=function(a,b,c,d){function e(f){f&&b.appendChild(typeof f==="string"?a.createTextNode(f):f)}for(;d<c.length;d++){let f=c[d];!_.he(f)||_.Gb(f)&&f.nodeType>0?e(f):_.Yb(f&&typeof f.length=="number"&&typeof f.item=="function"?_.Xd(f):f,e)}};_.ve=function(a){return _.se(document,a)};_.se=function(a,b){b=String(b);a.contentType==="application/xhtml+xml"&&(b=b.toLowerCase());return a.createElement(b)};_.we=function(a,b){a.appendChild(b)};_.xe=function(a){for(var b;b=a.firstChild;)a.removeChild(b)};
_.ye=function(a){return a&&a.parentNode?a.parentNode.removeChild(a):null};_.ze=function(a,b){return a&&b?a==b||a.contains(b):!1};_.ke=function(a){return a.nodeType==9?a:a.ownerDocument||a.document};je=function(a){this.j=a||_.u.document||document};_.n=je.prototype;_.n.H=function(a){return _.me(this.j,a)};_.n.getElementsByTagName=function(a,b){return(b||this.j).getElementsByTagName(String(a))};_.n.o=function(a,b,c){return _.ue(this.j,arguments)};_.n.appendChild=_.we;
_.n.append=function(a,b){te(_.ke(a),a,arguments,1)};_.n.canHaveChildren=function(a){if(a.nodeType!=1)return!1;switch(a.tagName){case "APPLET":case "AREA":case "BASE":case "BR":case "COL":case "COMMAND":case "EMBED":case "FRAME":case "HR":case "IMG":case "INPUT":case "IFRAME":case "ISINDEX":case "KEYGEN":case "LINK":case "NOFRAMES":case "NOSCRIPT":case "META":case "OBJECT":case "PARAM":case "SCRIPT":case "SOURCE":case "STYLE":case "TRACK":case "WBR":return!1}return!0};_.n.v=_.xe;_.n.removeNode=_.ye;
_.n.contains=_.ze;
}catch(e){_._DumpException(e)}
try{
_.Vi=function(a){var b=_.Td("script",a.ownerDocument);b&&a.setAttribute("nonce",b)};_.Wi=function(a,b){a.src=_.Rd(b);_.Vi(a)};_.Xi=function(a){if(!a)return null;a=_.K(a,4);var b;a===null||a===void 0?b=null:b=_.Qd(a);return b};_.Yi=function(a,b){a=_.rb(a.ka,b);return a!=null&&_.ya(a)||Array.isArray(a)};_.Zi=class extends _.P{constructor(a){super(a)}};
}catch(e){_._DumpException(e)}
try{
var aj=function(a,b){a<b?$i(a+1,b):_.Sc.log(Error("ba`"+a+"`"+b))},$i=function(a,b){if(bj){let c=_.ve("SCRIPT");c.async=!0;c.type="text/javascript";c.charset="UTF-8";_.Wi(c,bj);c.onerror=_.Jb(aj,a,b,c.src);_.ne("HEAD")[0].appendChild(c)}},cj=class extends _.P{constructor(a){super(a)}};var dj=_.G(_.bd,cj,17)||new cj,ej,bj=(ej=_.G(dj,_.Zi,1))?_.Xi(ej):null,fj,gj=(fj=_.G(dj,_.Zi,2))?_.Xi(fj):null,hj=function(){$i(1,2);if(gj){let a=_.ve("LINK");a.setAttribute("type","text/css");a.href=_.Rd(gj).toString();a.rel="stylesheet";let b=_.Td("style",document);b&&a.setAttribute("nonce",b);_.ne("HEAD")[0].appendChild(a)}};(function(){var a=_.Wd();if(_.R(a,18))hj();else{let b=_.ge(a,19)||0;window.addEventListener("load",()=>{window.setTimeout(hj,b)})}})();
}catch(e){_._DumpException(e)}
})(this.gbar_);
// Google Inc.
