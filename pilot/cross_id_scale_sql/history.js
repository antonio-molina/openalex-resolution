const groups = new Map();
for (const record of records) {
  const row = JSON.parse(record);
  const key = row.doi ? 'd:' + row.doi : 'w:' + row.w;
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(row);
}
return JSON.stringify(Array.from(groups.values()));
