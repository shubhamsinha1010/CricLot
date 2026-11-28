/** Public fantasy scoring tables — keep in sync with backend scoring_rules.py */

export type PointsRow = { action: string; points: string; note?: string };

export const APPEARANCE_ROWS: PointsRow[] = [
  { action: "In playing XI", points: "+2" },
  { action: "Man of the match", points: "+40" },
];

export const BATTING_ROWS: PointsRow[] = [
  { action: "Run", points: "+1" },
  { action: "Boundary (4)", points: "+1" },
  { action: "Six (6)", points: "+2" },
  { action: "30-run bonus", points: "+4" },
  { action: "50-run bonus", points: "+8" },
  { action: "100-run bonus", points: "+16" },
  { action: "Dismissal for a duck", points: "−2" },
];

export const STRIKE_RATE_ROWS: PointsRow[] = [
  { action: "Above 170", points: "+6" },
  { action: "150.01 – 170", points: "+4" },
  { action: "130 – 150", points: "+2" },
  { action: "60 – 70", points: "−2" },
  { action: "50 – 59.99", points: "−4" },
  { action: "Below 50", points: "−6" },
];

export const BOWLING_ROWS: PointsRow[] = [
  { action: "Wicket (except run out)", points: "+25" },
  { action: "Bowled / LBW bonus", points: "+8" },
  { action: "3-wicket haul", points: "+4" },
  { action: "4-wicket haul", points: "+8" },
  { action: "5-wicket haul", points: "+16" },
  { action: "Maiden over", points: "+12" },
];

export const ECONOMY_ROWS: PointsRow[] = [
  { action: "Below 5 runs per over", points: "+6" },
  { action: "5 – 5.99", points: "+4" },
  { action: "6 – 7", points: "+2" },
  { action: "10 – 11", points: "−2" },
  { action: "11.01 – 12", points: "−4" },
  { action: "Above 12", points: "−6" },
];

export const FIELDING_ROWS: PointsRow[] = [
  { action: "Catch", points: "+8" },
  { action: "Stumping", points: "+12" },
  { action: "Run out (direct hit)", points: "+12" },
  { action: "Run out (assist)", points: "+6" },
  { action: "3-catch haul", points: "+4" },
];

export const LEADERSHIP_ROWS: PointsRow[] = [
  { action: "Captain", points: "×3", note: "All points for that player" },
  { action: "Vice-captain", points: "×2", note: "All points for that player" },
];

export const SECTIONS: {
  id: string;
  title: string;
  intro?: string;
  rows: PointsRow[];
}[] = [
  {
    id: "appearance",
    title: "Appearance",
    rows: APPEARANCE_ROWS,
  },
  {
    id: "batting",
    title: "Batting",
    rows: BATTING_ROWS,
  },
  {
    id: "strike-rate",
    title: "Strike rate",
    intro: "Applies only if the batter faced at least 10 balls.",
    rows: STRIKE_RATE_ROWS,
  },
  {
    id: "bowling",
    title: "Bowling",
    rows: BOWLING_ROWS,
  },
  {
    id: "economy",
    title: "Economy rate",
    intro: "Applies only if the bowler bowled at least 2 overs.",
    rows: ECONOMY_ROWS,
  },
  {
    id: "fielding",
    title: "Fielding",
    rows: FIELDING_ROWS,
  },
  {
    id: "leadership",
    title: "Captain & vice-captain",
    intro:
      "Pick on your team console. If you skip it, we default to your two highest buys.",
    rows: LEADERSHIP_ROWS,
  },
];
