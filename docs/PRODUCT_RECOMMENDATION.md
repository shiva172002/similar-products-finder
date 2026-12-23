# Product recommendation

Normalize the category, brand, text and price blocks. Multiply each by the square root of its configured weight and concatenate them. The cosine score is the dot product divided by the product of vector norms. The score measures encoded similarity and can be decomposed into block contributions. The recommendation excludes the source and breaks score ties by product ID. Categories, brand, TF-IDF and overlapping price bands contribute 35%, 15%, 30% and 20% respectively. Compare product IDs 1 and 11 to inspect the 88.50% match.
