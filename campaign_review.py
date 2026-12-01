"""Build a local, browser-based review board for campaign drafts.

The page is self-contained and runs from the user's computer. It does not
upload data, generate images, send email, or publish to social media.
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_FILE = ROOT / "reports" / "campaign_drafts.json"
OUTPUT_FILE = ROOT / "reports" / "campaign_review.html"


def build_review_html(report):
    """Return a self-contained HTML review board for the supplied draft report."""
    payload = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OddlySane — Campaign Review</title>
<style>
:root{color-scheme:light;--ink:#252321;--muted:#706b65;--line:#e8e2da;--paper:#fff;--wash:#f6f3ee;--accent:#72523f}
*{box-sizing:border-box}body{margin:0;background:var(--wash);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header{padding:28px max(20px,calc((100% - 1100px)/2));background:#292622;color:#fff}
header h1{margin:0 0 5px;font-size:25px}header p{margin:0;color:#ded7cf}
main{max-width:1100px;margin:24px auto;padding:0 18px 50px}
.notice{padding:13px 16px;background:#fff8e9;border:1px solid #ead8b4;border-radius:10px;margin-bottom:20px}
.card{background:var(--paper);border:1px solid var(--line);border-radius:14px;margin:18px 0;padding:20px;box-shadow:0 3px 12px #20170d08}
.product{display:grid;grid-template-columns:minmax(180px,300px) 1fr;gap:22px}
.product img{width:100%;max-height:360px;object-fit:contain;background:#faf9f7;border-radius:10px}
h2{font-size:20px;margin:0 0 10px}h3{font-size:16px;margin:18px 0 8px}
.meta{color:var(--muted);font-size:14px}.price{font-weight:700;font-size:18px;margin:8px 0}
a{color:var(--accent);overflow-wrap:anywhere}
textarea{width:100%;min-height:105px;padding:11px;border:1px solid #d8d0c6;border-radius:8px;font:inherit;resize:vertical}
.brief{min-height:145px}.checks{display:grid;gap:9px;margin:10px 0}
.check{display:flex;gap:9px;align-items:flex-start}.check input{margin-top:5px}
.approval{border-top:1px solid var(--line);margin-top:18px;padding-top:15px;font-weight:600}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}
button{border:0;border-radius:8px;padding:11px 16px;background:var(--accent);color:#fff;font:600 14px system-ui;cursor:pointer}
button.secondary{background:#e9e3dc;color:var(--ink)}
.status{font-size:13px;color:var(--muted);margin-top:8px}
footer{color:var(--muted);font-size:13px;margin-top:30px}
@media(max-width:650px){.product{grid-template-columns:1fr}.product img{max-height:300px}}
</style>
</head>
<body>
<header><h1>OddlySane Campaign Review</h1><p>Private, local review board · Nothing is published automatically</p></header>
<main>
<div class="notice"><strong>Review carefully before approval.</strong> Confirm the live product page, price and stock; inspect the image; and read the original research article. A market signal is not proof of a trend or publisher endorsement. The review page runs locally in your browser; product images load from the OddlySane image CDN. Your draft data is not uploaded.</div>
<div id="campaigns"></div>
<div class="actions"><button id="export">Export reviewed campaign JSON</button><button class="secondary" id="reset">Reset edits</button></div>
<div id="status" class="status" aria-live="polite">Review edits are held in this browser page until you export them.</div>
<footer>Exporting records your review decisions only. It does not publish to Facebook or email anyone. Promotional image generation is a separate step and is not included yet.</footer>
</main>
<script id="campaign-data" type="application/json">""" + payload + """</script>
<script>
const original = JSON.parse(document.getElementById('campaign-data').textContent);
let state = structuredClone(original);
const root = document.getElementById('campaigns');
const el = (tag, attrs={}, text='') => {
  const node=document.createElement(tag);
  for (const [key,value] of Object.entries(attrs)) {
    if (key==='className') node.className=value;
    else if (key==='href' || key==='src' || key==='target' || key==='rel' || key==='type' || key==='aria-label' || key==='download') node.setAttribute(key,value);
  }
  if (text) node.textContent=text;
  return node;
};
function render(){
  root.replaceChildren();
  if(!state.drafts || !state.drafts.length){root.append(el('p',{},'No campaign drafts are available to review today.'));return;}
  state.drafts.forEach((draft,index)=>{
    const card=el('section',{className:'card'});
    const product=el('div',{className:'product'});
    const img=el('img',{src:draft.product_image_url||'',alt:'Authentic product image for '+draft.product_name,loading:'lazy'});
    product.append(img);
    const info=el('div');
    info.append(el('h2',{},draft.product_name||'Untitled product'));
    info.append(el('div',{className:'price'},draft.live_listed_price_for_reviewer||'Price not supplied'));
    const checkedAt=draft.price_verified_at ? new Date(draft.price_verified_at) : null;
    const checkedLabel=checkedAt && !Number.isNaN(checkedAt.getTime()) ? checkedAt.toLocaleString('en-IN') : 'verification time unavailable';
    info.append(el('div',{className:'meta'},'Price found in product page data · checked '+checkedLabel));
    info.append(el('p',{className:'meta'},'This is the product-page price parsed during the latest check, not a guaranteed checkout total. Tax, shipping, offers or checkout adjustments may explain a small difference from the amount shown to customers. Confirm the final customer-facing amount on the live page before approving or publishing.'));
    if(!checkedAt || (Date.now()-checkedAt.getTime())>30*60*1000){
      info.append(el('p',{className:'meta'},'⚠ This price check is over 30 minutes old or its timestamp is unavailable. Refresh the review page before relying on it.'));
    }
    info.append(el('div',{className:'meta'},'Match confidence: '+(draft.match_confidence||'not stated')+' · Score: '+(draft.match_score??'not stated')));
    const link=el('a',{href:draft.product_url||'#',target:'_blank',rel:'noopener noreferrer'},'Open live OddlySane product page ↗');
    info.append(link);
    const research=draft.research_angle_for_reviewer_only||{};
    info.append(el('h3',{},'Research lead — verify independently'));
    const article=el('a',{href:research.article_url||'#',target:'_blank',rel:'noopener noreferrer'},research.article_title||'No article supplied');
    info.append(article);
    info.append(el('p',{className:'meta'},(research.publisher||'Publisher not stated')+' · '+(research.note||'Check the original source before using this angle.')));
    product.append(info);card.append(product);

    const captionLabel=el('h3',{},'Facebook caption — editable');
    const caption=el('textarea',{'aria-label':'Facebook caption'},draft.facebook_caption_draft||'');
    caption.addEventListener('input',()=>{draft.facebook_caption_draft=caption.value;});
    card.append(captionLabel,caption);

    card.append(el('h3',{},'Creative brief — editable'));
    const brief=el('textarea',{className:'brief','aria-label':'Creative brief'},draft.creative_brief||'');
    brief.addEventListener('input',()=>{draft.creative_brief=brief.value;});
    card.append(brief);

    card.append(el('h3',{},'Review checklist'));
    const checks=el('div',{className:'checks'});
    (draft.review_checklist||[]).forEach((label,checkIndex)=>{
      const row=el('label',{className:'check'});
      const input=el('input',{type:'checkbox'});
      input.checked=Boolean(draft.review_checks&&draft.review_checks[checkIndex]);
      input.addEventListener('change',()=>{
        draft.review_checks=draft.review_checks||[];
        draft.review_checks[checkIndex]=input.checked;
        const approve=card.querySelector('.approval input');
        if(approve && !input.checked) approve.checked=false;
        draft.approved_for_publishing=false;
      });
      row.append(input,el('span',{},label));checks.append(row);
    });
    card.append(checks);

    const approval=el('label',{className:'approval check'});
    const approveBox=el('input',{type:'checkbox'});
    approveBox.checked=draft.approved_for_publishing===true;
    approveBox.addEventListener('change',()=>{
      const allDone=(draft.review_checklist||[]).every((_,i)=>Boolean(draft.review_checks&&draft.review_checks[i]));
      if(approveBox.checked&&!allDone){approveBox.checked=false;document.getElementById('status').textContent='Complete every review checklist item before approving this draft.';return;}
      draft.approved_for_publishing=approveBox.checked;
      draft.publishing_status=approveBox.checked?'human_approved_not_published':'draft_only';
      draft.reviewed_at=approveBox.checked?new Date().toISOString():null;
    });
    approval.append(approveBox,el('span',{},'I have reviewed this campaign and approve it for manual publishing. (This does not publish it.)'));
    card.append(approval);
    card.append(el('div',{className:'status'},'Current state: '+(draft.approved_for_publishing?'Human-approved · not published':'Draft only · approval required')));
    root.append(card);
  });
}
document.getElementById('export').addEventListener('click',()=>{
  const output={...state,review_exported_at:new Date().toISOString(),publishing_performed:false,email_sent:false};
  const blob=new Blob([JSON.stringify(output,null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob);const a=el('a',{href:url,download:'campaign_reviewed.json'});
  document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url);
  document.getElementById('status').textContent='Reviewed JSON exported to your Downloads folder. No email or Facebook action was taken.';
});
document.getElementById('reset').addEventListener('click',()=>{state=structuredClone(original);render();document.getElementById('status').textContent='Edits reset.';});
render();
</script>
</body></html>"""


def main():
    if not INPUT_FILE.exists():
        raise SystemExit("Campaign drafts not found. Run: python daily_pipeline.py")
    # Refresh product-page data and rebuild drafts immediately before review.
    from campaign_verifier import main as verify_campaigns
    from campaign_drafter import main as rebuild_drafts
    print("Refreshing product-page data before opening the review board...")
    verify_campaigns()
    rebuild_drafts()
    report = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(build_review_html(report), encoding="utf-8")
    print(f"Campaign review page created: {OUTPUT_FILE.relative_to(ROOT)}")
    print("Open this HTML file in your browser. Review and export decisions locally.")
    print("Nothing is emailed or published.")


if __name__ == "__main__":
    main()
