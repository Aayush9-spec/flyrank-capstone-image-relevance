import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Image, Post
from app.services.matching import match_images


LIMIT = 5


def main():
    db = SessionLocal()

    try:
        posts = db.scalars(
            select(Post).order_by(Post.id)
        ).all()

        print(f"\nEvaluating {len(posts)} posts")
        print("=" * 90)

        total_accepted = 0
        total_candidates = 0

        for post in posts:
            response = match_images(
                db=db,
                post_id=post.id,
                tenant_id=post.tenant_id,
                limit=LIMIT,
            )

            print(f"\nPOST {post.id}: {post.title}")
            print("-" * 90)

            if not response.matches:
                print("No matching candidates available.")
                continue

            for match in response.matches:
                image = db.get(Image, match.image_id)
                subject = getattr(image, "subject", "Unknown")
                category = getattr(image, "category", "Unknown")

                status = "ACCEPTED" if match.accepted else "REJECTED"

                print(
                    f"#{match.rank} | Image {match.image_id} | "
                    f"Score: {match.similarity_score:.4f} | "
                    f"{status}"
                )
                print(f"   Subject: {subject} | Category: {category}")
                print(f"   Reason: {match.reason}")

                total_candidates += 1
                if match.accepted:
                    total_accepted += 1

            print(f"Best match ID: {response.best_match_id}")
            print(f"Explanation: {response.explanation}")

        print("\n" + "=" * 90)
        print("EVALUATION SUMMARY")
        print(f"Posts evaluated: {len(posts)}")
        print(f"Candidates evaluated: {total_candidates}")
        print(f"Accepted candidates: {total_accepted}")
        print(f"Rejected candidates: {total_candidates - total_accepted}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
