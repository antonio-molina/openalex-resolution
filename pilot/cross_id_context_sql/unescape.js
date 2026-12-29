const entities = __ENTITIES__;
const separators = new Set(__ENTITY_SEPARATORS__.split('|'));

function decoded(raw) {
  return raw.replace(/&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)/g, (whole, entity) => {
    if (entity.startsWith('#')) {
      const n = entity[1].toLowerCase() === 'x' ? parseInt(entity.slice(2), 16) : parseInt(entity.slice(1), 10);
      if (n === 0 || n > 0x10ffff || (n >= 0xd800 && n <= 0xdfff)) return '\ufffd';
      return String.fromCodePoint(n);
    }
    for (let end = entity.length; end >= 2; end--) {
      const prefix = entity.slice(0, end);
      if (Object.prototype.hasOwnProperty.call(entities, prefix)) return entities[prefix] + entity.slice(end);
      if (separators.has(prefix)) return ' ' + entity.slice(end);
    }
    return whole;
  });
}
return affiliations.filter(raw => raw).map(decoded);
