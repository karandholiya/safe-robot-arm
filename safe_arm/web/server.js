// The line to the robot program on this computer.
// The page on the web has no program behind it and uses playback.js instead.
export const call = async (u, b) => {
  const r = await fetch(
    u,
    b === undefined
      ? {}
      : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)},
  );
  if (!r.ok) throw Error(r.status);
  return r.json();
};

export async function image(url) {
  const r = await fetch(url);
  return r.status === 200 ? URL.createObjectURL(await r.blob()) : null;
}
