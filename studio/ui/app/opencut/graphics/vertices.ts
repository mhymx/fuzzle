// OpenCut Classic cf5e79e, MIT. Polygon vertices and star adapted for editable SVG points.
interface Point {x:number;y:number}
export function buildPolygonVertices({
	centerX,
	centerY,
	radius,
	sides,
}: {
	centerX: number;
	centerY: number;
	radius: number;
	sides: number;
}): Point[] {
	return Array.from({ length: sides }, (_, index) => {
		const angle = -Math.PI / 2 + (index * Math.PI * 2) / sides;
		return {
			x: centerX + Math.cos(angle) * radius,
			y: centerY + Math.sin(angle) * radius,
		};
	});
}


export function starVertices(points:number,depth=.46){
 const outerRadius=50,innerRadius=outerRadius*depth,centerX=50,centerY=50,out:Point[]=[]
 for (let index = 0; index < points * 2; index++) {
			const radius = index % 2 === 0 ? outerRadius : innerRadius;
			const angle = -Math.PI / 2 + (index * Math.PI) / points;
			const x = centerX + Math.cos(angle) * radius;
			const y = centerY + Math.sin(angle) * radius;

			out.push({x,y})
 }
 return out
}