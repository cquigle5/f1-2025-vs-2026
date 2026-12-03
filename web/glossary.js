/**
 * F1 glossary -- one plain-language sentence per term, for readers with no
 * F1 background. Keys are matched case-sensitively against whole words/
 * phrases in the page copy by wrapTerms() in index.html.
 */
const GLOSSARY = {
  "DRS": "A flap on the rear wing that a driver can open on certain straights to reduce drag and go faster, used only when closely following another car.",
  "Overtake Mode": "A 2026 feature that lets a driver use extra electric power for a short burst to help pass, replacing DRS.",
  "active aero": "Wings on the front and rear of a 2026 car that physically change shape to cut drag on straights and add grip in corners.",
  "pit stop": "A stop at the team's garage during a race to change tires or fix the car, which costs time on track.",
  "safety car": "A car sent out to slow the whole field to a controlled pace after a serious incident, bunching the cars back up.",
  "virtual safety car": "A rule that forces all cars to slow to a set lap time after an incident, without an actual car leading them around the track.",
  "ground effect": "A way of shaping the floor of the car to suck it toward the track, generating grip without relying as much on wings.",
  "downforce": "Aerodynamic force that pushes a car down onto the track, increasing grip and cornering speed at the cost of making it harder to follow another car closely.",
  "dirty air": "Turbulent, disturbed air left behind a car, which reduces downforce for anyone following and makes it harder to get close enough to pass.",
  "undercut": "A strategy where a driver pits earlier than a rival, hoping fresh tires let them gain enough time to come out ahead once the rival also stops.",
  "grid": "The starting lineup and positions for a race, set by qualifying performance the day before.",
  "podium": "The top three finishing positions in a race, who stand on the winners' platform afterward.",
};

/**
 * Wrap every occurrence of a glossary term inside `root` with a hoverable
 * <span class="term">, skipping text already inside a .term, script, style,
 * select or svg. Longer terms are matched first so "virtual safety car"
 * doesn't get pre-empted by "safety car".
 */
function wrapGlossaryTerms(root) {
  const terms = Object.keys(GLOSSARY).sort((a, b) => b.length - a.length);
  const pattern = new RegExp(`\\b(${terms.map(t => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})\\b`, "g");

  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      const tag = node.parentElement && node.parentElement.tagName;
      if (!tag) return NodeFilter.FILTER_REJECT;
      if (["SCRIPT", "STYLE", "SELECT", "OPTION"].includes(tag)) return NodeFilter.FILTER_REJECT;
      if (node.parentElement.closest(".term")) return NodeFilter.FILTER_REJECT;
      if (node.parentElement.closest("svg")) return NodeFilter.FILTER_REJECT;
      return pattern.test(node.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    },
  });

  const targets = [];
  let n;
  while ((n = walker.nextNode())) targets.push(n);

  targets.forEach(node => {
    pattern.lastIndex = 0;
    const text = node.nodeValue;
    const frag = document.createDocumentFragment();
    let last = 0, m;
    while ((m = pattern.exec(text))) {
      if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
      const span = document.createElement("span");
      span.className = "term";
      span.tabIndex = 0;
      span.textContent = m[0];
      span.setAttribute("data-def", GLOSSARY[m[0]]);
      frag.appendChild(span);
      last = m.index + m[0].length;
    }
    if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
    node.parentNode.replaceChild(frag, node);
  });
}
