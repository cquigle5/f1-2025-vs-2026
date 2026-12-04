/**
 * Regulation-era timeline content: one entry per rule era, with a
 * plain-language blurb for someone with no F1 background, a real
 * photo of that era's car, and a short photo credit.
 *
 * Photos are real, CC-licensed photographs (not illustrations), sourced
 * from Wikimedia Commons -- see the "Photo credits" note in the footer
 * for full attribution and links.
 */
const ERAS = [
  {
    year: 1950,
    label: "1950",
    title: "The first World Championship",
    text: "Formula One's inaugural season ran to a near-blank-slate rulebook. Cars were front-engined and cigar-shaped, closer to road-going sports cars than modern racers -- and Alfa Romeo's dominant 158 won every round it entered.",
    img: "img/eras/1950_alfa_158.jpg",
    credit: "David Merrett",
  },
  {
    year: 1961,
    label: "1961",
    title: "Rear engines, and a smaller formula",
    text: "A new 1.5-litre engine limit arrived just as teams were switching from front- to rear/mid-mounted engines, following Cooper's lead. Within a couple of seasons the whole grid had reshaped itself around the layout still used today.",
    img: "img/eras/1961_ferrari_156.jpg",
    credit: "David Merrett",
  },
  {
    year: 1970,
    label: "1970",
    title: "Wings and wedge-shaped aero",
    text: "Downforce-generating wings, briefly banned after early crashes, returned under stricter rules. Designers like Lotus's Colin Chapman began shaping the entire car -- not just bolting on wings -- to cut through the air and stay planted.",
    img: "img/eras/1970_lotus_72.jpg",
    credit: "David Merrett",
  },
  {
    year: 1985,
    label: "1985",
    title: "Turbo power goes past 1,000 hp",
    text: "Forced-induction turbo engines, permitted since the late 1970s, were by the mid-1980s producing qualifying boost levels unofficially estimated well over 1,000 horsepower -- numbers so extreme the FIA began planning to rein them in.",
    img: "img/eras/1985_mclaren_mp42b.jpg",
    credit: "David Merrett",
  },
  {
    year: 1988,
    label: "1988",
    title: "Turbo era's last, dominant season",
    text: "1988 was turbo F1's high-water mark and swan song: McLaren's MP4/4 won 15 of 16 races before turbocharged engines were banned outright the following year, in the name of cost and safety.",
    img: "img/eras/1988_mclaren_mp44.jpg",
    credit: "David Merrett",
  },
  {
    year: 2005,
    label: "2005",
    title: "One set of tires, one qualifying lap",
    text: "New rules forced drivers to make a single set of tires last an entire Grand Prix, and set the qualifying order with one flying lap carrying race fuel -- rewarding race pace over raw single-lap speed.",
    img: "img/eras/2005_renault_r25.jpg",
    credit: "David Merrett",
  },
  {
    year: 2009,
    label: "2009",
    title: "Clean-sheet aero, hybrid power arrives",
    text: "Slick tires returned and wings were reshaped to cut the turbulent air cars leave behind them, while an optional hybrid energy-recovery system (KERS) appeared for the first time. The shake-up was so disruptive that underdog team Brawn GP won the championship in its only season of existence.",
    img: "img/eras/2009_brawn_bgp001.jpg",
    credit: "David Merrett",
  },
  {
    year: 2011,
    label: "2011",
    title: "DRS and high-wear tires",
    text: "A flap drivers could open on straights (DRS) made passing easier, while tires designed to wear out fast forced more pit stops and varied strategy.",
    img: "img/eras/2011_redbull_rb7.jpg",
    credit: "Dhonsky357",
  },
  {
    year: 2014,
    label: "2014",
    title: "Hybrid turbo engines",
    text: "Cars switched to 1.6-litre turbo engines paired with hybrid electric systems, trading some outright power for far better fuel efficiency.",
    img: "img/eras/2014_mercedes_w05.jpg",
    credit: "nhayashida",
  },
  {
    year: 2017,
    label: "2017",
    title: "Wider, faster cars",
    text: "Wider bodies, bigger wings, and fatter tires added huge amounts of downforce and grip, making cars dramatically faster through corners.",
    img: "img/eras/2017_ferrari_sf70h.jpg",
    credit: "Pedro Mendes",
  },
  {
    year: 2022,
    label: "2022",
    title: "Ground-effect cars",
    text: "A return to shaped underfloor tunnels (ground effect) let cars generate grip without relying as much on wings, meant to let cars follow each other more closely.",
    img: "img/eras/2022_redbull_rb18.jpg",
    credit: "David Merrett",
  },
  {
    year: 2026,
    label: "2026",
    title: "Smaller, electric-leaning cars",
    text: "Cars shrink and lighten, front and rear wings can now change shape on track (active aero), and DRS is replaced by an electric Overtake Mode. Power is split almost evenly between the combustion engine and an electric motor, running on 100% sustainable fuel -- changes the FIA has tied directly to its goal of Net Zero carbon by 2030.",
    img: "img/eras/2026_alpine_a526.jpg",
    credit: "Liauzh",
  },
];
