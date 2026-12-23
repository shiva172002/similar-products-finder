# From a sentence to model inputs

Natural language processing converts human language to representations a program can use. Here the same Python function cleans a training sentence and a live request. Pandas loads the source, checks required fields, fills missing titles, rejects missing text and invalid labels, and removes duplicate IDs and normalized text. The original review remains available for comparison.

## Text preprocessing

```mermaid
flowchart LR
  Raw --> Unicode[NFKC and HTML entities]
  Unicode --> Lowercase --> Strip[Remove markup, scripts, URLs and email]
  Strip --> Expand[Expand contractions and common emoji]
  Expand --> Repeats[Limit long letter runs]
  Repeats --> Spaces[Collapse punctuation and whitespace]
  Spaces --> Clean
```

Try “The battery isn't good!!!” in the analyzer. It becomes “the battery is not good”. Dropping common words blindly would lose the effect of “not”. The classifier retains stop words. Keyword summaries suppress many common English terms while retaining negation. The cleaner maps selected emoji to words and caps runs of three or more repeated letters at two. It is neither a spell checker nor a full grammar parser.

## Tokenization and vectorization

```mermaid
flowchart TD
  Train[Training text only] --> Adapt[Adapt TextVectorization] --> Vocabulary[Save ordered vocabulary]
  Clean[Clean text] --> Words[Whitespace tokens]
  Words --> Pairs[Append adjacent word pairs]
  Pairs --> Lookup
  Vocabulary --> Lookup
  Lookup --> Pad[Pad with zero or truncate to 128 IDs]
  Pad --> Tensor[Batch by 128 integer matrix]
```

A unigram is one word, a bigram is an adjacent pair and a trigram contains three words. “not good” gives the features “not”, “good” and “not good”. Each known feature maps to its learned vocabulary index. ID 1 means out of vocabulary. ID 0 pads the end of short inputs. Words come first, then pairs. A sentence of n words has 2n − 1 candidate IDs. Long inputs can lose pairs or later words. NLP Insights displays the real IDs, the padded sequence and a preview of the learned vectors.

## Embedding lookup

```mermaid
flowchart LR
  ID[Token ID] --> Row[Select row in 3753 by 128 matrix]
  Row --> Vector[128 learned coordinates]
  Vector --> Mask[Exclude padding]
  Mask --> Mean[One 128-value average per review]
```

Token IDs indicate positions in a table. A larger index has no intrinsic sentiment. Embeddings start as learned parameters and are updated through the loss. Repeated words contribute repeatedly to the mean.

## Three kinds of evidence

1. A document count reports how many reviews in the selected group mention a word or adjacent pair. Repetition inside a single review counts once.
2. TF-IDF ranks terms within a review. The vectorizer learns training-set document frequencies for unigrams, bigrams and trigrams. A distinctive phrase receives more weight than a term seen everywhere. Newly invented phrases may have no learned score.
3. Occlusion removes all occurrences of one known word, vectorizes the modified text and runs inference again. For up to 40 distinct words, the displayed effect is 100 times the original positive-minus-negative probability minus the modified positive-minus-negative probability. A positive effect is green. Removing a word changes adjacent pairs and the pooling denominator. Effects are neither additive nor causal.

A separate dictionary finds product aspects in clauses split at punctuation or contrast words. The same whole-review network estimates each matching clause. If two features occur together, they can inherit the same sentiment. This is a heuristic approximation of aspect sentiment.
