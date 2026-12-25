// Coordinates are relative to the photograph, excluding object-fit letterboxing.
export function placement(w,h,iw,ih) {
  const k=Math.min(w/iw,h/ih);
  return {x:(w-iw*k)/2,y:(h-ih*k)/2,w:iw*k,h:ih*k};
}
export function point(box,x,y) {
  const u=(x-box.x)/box.w,v=(y-box.y)/box.h;
  return u>=0 && v>=0 && u<=1 && v<=1 ? {u,v} : null;
}
