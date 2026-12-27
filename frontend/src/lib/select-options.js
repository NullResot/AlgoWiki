// Reka reserves the empty string for clearing. Keep API filter values typed,
// including "", false and 0, and use a nonempty key only inside the picker.
export function selectedKey(items, value) {
  let index = items.findIndex(item => Object.is(item.value, value));
  // Route queries carry numeric IDs as strings. Prefer exact matches above.
  if (index < 0 && value != null) {
    index = items.findIndex(item => String(item.value) === String(value));
  }
  return index < 0 ? "" : String(index);
}

export function optionForKey(items, key) {
  if (typeof key !== "string" || !/^(0|[1-9]\d*)$/.test(key)) return;
  return items[Number(key)];
}
