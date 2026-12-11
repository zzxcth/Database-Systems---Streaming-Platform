export default function StatCard({label,value}){return <div className="panel stat"><p>{label}</p><strong>{value??'—'}</strong></div>}
