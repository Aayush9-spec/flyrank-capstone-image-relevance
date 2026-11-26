from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Post, PostEmbedding
from app.services.embedding import generate_embedding


TENANT_ID = 1

POSTS = [
    {
        "title": "Gray Wolves in Their Natural Habitat",
        "category": "wildlife",
        "content": (
            "Gray wolves are social wild animals that live in packs. "
            "They have thick fur, strong legs, pointed ears, and play "
            "an important role in maintaining healthy ecosystems."
        ),
    },
    {
        "title": "Deer Grazing in the Wilderness",
        "category": "wildlife",
        "content": (
            "Deer are herbivorous mammals commonly found in forests "
            "and grasslands. They have slender legs, alert ears, and "
            "antlers in many species."
        ),
    },
    {
        "title": "Eagles and Their Hunting Skills",
        "category": "wildlife",
        "content": (
            "Eagles are powerful birds of prey with sharp eyesight, "
            "strong talons, and hooked beaks. They use their wings "
            "to soar above landscapes while searching for food."
        ),
    },
    {
        "title": "Exploring the World of Motorcycles",
        "category": "vehicles",
        "content": (
            "Motorcycles are two-wheeled motor vehicles designed "
            "for personal transportation. Their engines, frames, "
            "wheels, and handlebars make them suitable for road travel."
        ),
    },
    {
        "title": "Bicycles for Everyday Transportation",
        "category": "vehicles",
        "content": (
            "Bicycles are human-powered vehicles with two wheels, "
            "pedals, handlebars, and a frame. They provide an efficient "
            "way to travel, exercise, and explore urban areas."
        ),
    },
    {
        "title": "Fresh Food and Healthy Eating",
        "category": "food",
        "content": (
            "Fresh food and everyday meals include colorful bowls "
            "of prepared food, fresh fruits, vegetables, leafy greens, "
            "hamburgers, sandwiches, toast, and nutritious ingredients. "
            "Food photography captures meals, fresh produce, grocery "
            "displays, and ingredients arranged for healthy eating."
        ),
    },
    {
        "title": "The Beauty of Mountain Landscapes",
        "category": "nature",
        "content": (
            "Mountain landscapes feature elevated peaks, valleys, "
            "lakes, forests, and natural scenery. These environments "
            "support diverse ecosystems and offer beautiful views."
        ),
    },
    {
        "title": "Forests and the Importance of Trees",
        "category": "nature",
        "content": (
            "Forests are ecosystems filled with trees, plants, "
            "and wildlife. Trees absorb carbon dioxide, produce oxygen, "
            "protect soil, and provide habitats for many species."
        ),
    },
]


def main():
    db = SessionLocal()
    created = 0
    skipped = 0

    try:
        for item in POSTS:
            existing = (
                db.query(Post)
                .filter(
                    Post.tenant_id == TENANT_ID,
                    Post.title == item["title"],
                )
                .first()
            )

            if existing:
                embedding = (
                    db.query(PostEmbedding)
                    .filter(
                        PostEmbedding.post_id == existing.id,
                        PostEmbedding.model_name
                        == settings.ollama_embedding_model,
                    )
                    .first()
                )

                if embedding:
                    print(f"SKIPPED: {item['title']}")
                    skipped += 1
                    continue

                post = existing
            else:
                post = Post(
                    tenant_id=TENANT_ID,
                    title=item["title"],
                    content=item["content"],
                    category=item["category"],
                    slug=item["title"].lower()
                    .replace(" ", "-")[:200],
                )
                db.add(post)
                db.flush()

            embedding = (
                db.query(PostEmbedding)
                .filter(
                    PostEmbedding.post_id == post.id,
                    PostEmbedding.model_name
                    == settings.ollama_embedding_model,
                )
                .first()
            )

            if not embedding:
                embedding_text = " ".join(
                    filter(
                        None,
                        [post.title, post.category, post.content],
                    )
                )

                vector, _ = generate_embedding(embedding_text)

                db.add(
                    PostEmbedding(
                        post_id=post.id,
                        model_name=settings.ollama_embedding_model,
                        vector=vector,
                    )
                )

            db.commit()
            created += 1
            print(f"CREATED: {post.title} (ID: {post.id})")

        print("\nSeeding completed.")
        print("Created or repaired:", created)
        print("Skipped:", skipped)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
