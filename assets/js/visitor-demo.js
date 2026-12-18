// Synthetic preview only. Never use as a fallback for live data.
if (['localhost', '127.0.0.1'].includes(location.hostname)) {
  // Representative label coordinates, followed by simulated counts for each period.
  const regions = [
    ['Argentina',-64,-35,0,12,48], ['Australia',134,-26,27,106,509],
    ['Brazil',-52,-10,11,45,220], ['Canada',-106,56,38,132,604],
    ['Chile',-71,-30,0,0,41], ['China',104,35,174,688,3150],
    ['Egypt',30,27,0,13,55], ['Finland',26,64,0,19,83],
    ['France',2,46,15,60,219], ['Germany',11,51,42,159,705],
    ['Hong Kong',114,22,207,825,3800], ['India',79,22,58,216,1003],
    ['Indonesia',117,-3,9,39,122], ['Japan',139,37,28,118,532],
    ['Kenya',37,0,0,0,25], ['Mexico',-102,23,6,23,95],
    ['New Zealand',172,-42,0,15,71], ['Nigeria',8,9,0,8,31],
    ['Singapore',104,1,54,204,903], ['South Africa',25,-29,6,25,108],
    ['South Korea',128,36,22,93,359], ['Spain',-4,40,14,58,230],
    ['Sweden',15,61,7,32,121], ['United Kingdom',-3,55,39,173,707],
    ['United States',-98,39,251,926,4205]
  ];
  window.visitorDemo = {regions, views: [2854, 10925, 49618]};
}
