from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import ChatMessage, ChatSession, Document, DocumentChunk
from ..schemas.api import AnalyticsDocument, AnalyticsResponse


def get_analytics(session: Session, owner_id: str) -> AnalyticsResponse:
    documents = session.scalars(select(Document).where(Document.owner_id == owner_id)
                                .order_by(Document.uploaded_at.desc())).all()
    metadata = session.execute(select(DocumentChunk.document_id, DocumentChunk.page_number,
                                      DocumentChunk.section_heading).join(Document)
                               .where(Document.owner_id == owner_id)).all()
    by_document: dict[str, dict] = defaultdict(lambda: {"chunks": 0, "pages": set(), "sections": set()})
    for document_id, page_number, section in metadata:
        entry = by_document[document_id]
        entry["chunks"] += 1
        if page_number is not None:
            entry["pages"].add(page_number)
        if section:
            entry["sections"].add(section)
    file_types = Counter(document.file_type.upper() for document in documents)
    dates = Counter(document.uploaded_at.date().isoformat() for document in documents)
    today = datetime.now(timezone.utc).date()
    uploads = [{"date": (today - timedelta(days=offset)).isoformat(),
                "count": dates.get((today - timedelta(days=offset)).isoformat(), 0)}
               for offset in range(13, -1, -1)]
    graph_nodes = []
    graph_edges = []
    for document in documents[:8]:
        graph_nodes.append({"id": document.id, "label": document.filename, "kind": "document",
                            "weight": by_document[document.id]["chunks"]})
        for section in sorted(by_document[document.id]["sections"])[:4]:
            node_id = f"{document.id}:{section}"
            graph_nodes.append({"id": node_id, "label": section, "kind": "section", "weight": 1})
            graph_edges.append({"source": document.id, "target": node_id})
    analytic_documents = [AnalyticsDocument(
        id=document.id, filename=document.filename, file_type=document.file_type,
        processing_status=document.processing_status, uploaded_at=document.uploaded_at,
        chunk_count=by_document[document.id]["chunks"],
        page_count=len(by_document[document.id]["pages"]),
        section_count=len(by_document[document.id]["sections"]),
    ) for document in documents]
    questions = session.scalar(select(func.count(ChatMessage.id)).join(ChatSession)
                               .where(ChatSession.owner_id == owner_id, ChatMessage.role == "user")) or 0
    conversations = session.scalar(select(func.count(ChatSession.id))
                                   .where(ChatSession.owner_id == owner_id)) or 0
    usage = session.execute(select(func.coalesce(func.sum(ChatMessage.input_tokens), 0),
                                   func.coalesce(func.sum(ChatMessage.output_tokens), 0))
                            .join(ChatSession).where(ChatSession.owner_id == owner_id)).one()
    return AnalyticsResponse(
        summary={"documents": len(documents), "chunks": len(metadata),
                 "pages": sum(item.page_count for item in analytic_documents),
                 "questions": questions, "conversations": conversations,
                 "input_tokens": usage[0], "output_tokens": usage[1]},
        file_types=[{"name": name, "count": count} for name, count in file_types.items()],
        uploads=uploads, documents=analytic_documents,
        graph={"nodes": graph_nodes, "edges": graph_edges},
    )

