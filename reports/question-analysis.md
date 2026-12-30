# Question Analysis and Duplicate Audit

**Course Unit:** SDS 6217 Advanced Machine Learning  
**Programme:** MSc Public Health Data Science  
**Name:** Cavin Otieno Ouma  
**Registration Number:** SDS6/46982/2024  
**Institution:** University of Nairobi, Department of Mathematics

## 1. Summary Statistics

| Metric | Value |
| --- | --- |
| Literal question-mark count in the source document | 530 |
| Distinct questions extracted | 508 |
| Unique questions | 435 |
| Exact duplicates | 37 |
| Near-duplicates (reworded) | 36 |
| Duplicate clusters | 66 |
| Questions linked to a written answer | 484 |
| Answer headings with no answer body in the source | 29 |

## 2. Method

Questions are normalised by lower-casing, removing Markdown emphasis, stripping the leading exam marker (for example "7 / 15 "), removing punctuation and dropping stop words. Two questions with an identical normalised form are exact duplicates. Remaining pairs are compared with two independent signals, TF-IDF cosine similarity over the normalised token set and the difflib character ratio. A pair is treated as a near-duplicate when either signal clears its threshold (cosine >= 0.70 or ratio >= 0.86).

Clusters are built by anchoring every question to the canonical representative of an existing cluster rather than to every member. This avoids single-linkage chaining, which would otherwise merge unrelated questions through intermediate matches. After clustering, the clearest phrasing is re-elected as canonical and any member that no longer clears the threshold is ejected into a cluster of its own.

## 3. Thematic Grouping

| Theme | Questions | Unique | Duplicate | Near-duplicate |
| --- | --- | --- | --- | --- |
| Reinforcement Learning and Control | 110 | 88 | 14 | 8 |
| Generative AI and Multimodal Learning | 74 | 68 | 0 | 6 |
| Bias, Variance and Fairness | 62 | 53 | 0 | 9 |
| Data Preparation and Quality | 56 | 46 | 8 | 2 |
| Model Evaluation and Metrics | 53 | 46 | 3 | 4 |
| Classification and Decision Boundaries | 46 | 41 | 0 | 5 |
| Supervised Learning and Regression | 37 | 32 | 3 | 2 |
| Unsupervised Learning and Clustering | 27 | 21 | 6 | 0 |
| Neural Networks and Representation Learning | 22 | 20 | 2 | 0 |
| ML Paradigms and Problem Framing | 14 | 13 | 1 | 0 |
| Applied Problem Solving and Case Studies | 4 | 4 | 0 | 0 |
| Model Deployment and Lifecycle | 3 | 3 | 0 | 0 |

## 4. Duplicate and Near-Duplicate Audit

### Cluster 3 (size 2)

**Retain - Q3:** How does generative AI use text inputs to create code?

- Near-duplicate - Q59 (71.7%): Can generative AI create programming code from text?

### Cluster 8 (size 2)

**Retain - Q8:** How can reinforcement learning help robots learn to walk?

- Duplicate - Q78 (100.0%): Can reinforcement learning help robots learn to walk?

### Cluster 13 (size 2)

**Retain - Q13:** How can models combine text and images to generate videos?

- Near-duplicate - Q70 (75.3%): Can AI combine images and text to create videos?

### Cluster 26 (size 2)

**Retain - Q26:** How does regression differ from classification in supervised learning?

- Near-duplicate - Q56 (85.2%): How does regression differ from classification in machine learning?

### Cluster 29 (size 3)

**Retain - Q29:** How can a model generate both an image and text?

- Near-duplicate - Q43 (72.4%): How can a model generate an image and text simultaneously?
- Near-duplicate - Q47 (80.4%): Can models generate both an image and text simultaneously?

### Cluster 30 (size 2)

**Retain - Q30:** Can generative AI combine multiple audio and video inputs together?

- Near-duplicate - Q82 (76.8%): Can generative AI combine multiple inputs to create video?

### Cluster 47 (size 2)

**Retain - Q49:** How does supervised learning help predict future house prices?

- Near-duplicate - Q55 (72.9%): What data helps a model predict future house prices?

### Cluster 68 (size 2)

**Retain - Q74:** How do rewards and penalties help robots learn to walk around?

- Near-duplicate - Q84 (92.0%): How do rewards and penalties help robots learn to walk?

### Cluster 71 (size 2)

**Retain - Q77:** Could reinforcement learning help a model summarize articles better?

- Near-duplicate - Q80 (93.7%): How does reinforcement learning help a model summarize articles?

### Cluster 129 (size 2)

**Retain - Q139:** What are the trade-offs between precision and recall?

- Duplicate - Q147 (100.0%): What are the trade-offs between precision and recall?

### Cluster 133 (size 2)

**Retain - Q143:** How does the classification threshold affect precision and recall metrics?

- Duplicate - Q148 (100.0%): How does the classification threshold affect precision and recall metrics?

### Cluster 134 (size 2)

**Retain - Q144:** When should I use the F1 score instead of accuracy?

- Near-duplicate - Q145 (73.2%): When should I prioritize the F1 score over accuracy?

### Cluster 135 (size 2)

**Retain - Q146:** How do ROC curves help in evaluating models across all thresholds?

- Near-duplicate - Q154 (78.8%): How do ROC curves evaluate quality across all thresholds?

### Cluster 159 (size 2)

**Retain - Q173:** How can regularization cause prediction bias in my model?

- Near-duplicate - Q191 (72.5%): How can biased sampling cause prediction bias in my model?

### Cluster 168 (size 2)

**Retain - Q182:** Can regularization be adjusted to fix identified prediction bias?

- Near-duplicate - Q252 (77.1%): How can regularization be adjusted to fix model bias?

### Cluster 178 (size 2)

**Retain - Q193:** How is binary classification expanded for multi-class problems?

- Near-duplicate - Q196 (96.1%): How is binary classification extended to multi-class problems?

### Cluster 184 (size 2)

**Retain - Q200:** What are the differences between multi-class and multi-label classification?

- Near-duplicate - Q202 (88.3%): Can you explain the difference between multi-class and multi-label classification?

### Cluster 199 (size 2)

**Retain - Q216:** How do Precision-Recall curves help when data is imbalanced?

- Near-duplicate - Q217 (86.3%): How do Precision-Recall curves help with imbalanced datasets?

### Cluster 200 (size 2)

**Retain - Q218:** How does Log Loss differ from Squared Loss in training?

- Near-duplicate - Q219 (75.1%): How do regularization and log loss differ in model training?

### Cluster 207 (size 4)

**Retain - Q226:** How does insufficient feature data contribute to model bias?

- Near-duplicate - Q230 (88.4%): How do insufficient features contribute to high model bias?
- Near-duplicate - Q234 (81.2%): How does insufficient data diversity contribute to model bias?
- Near-duplicate - Q236 (88.9%): How does insufficient feature selection contribute to model bias?

### Cluster 208 (size 2)

**Retain - Q227:** Does insufficient feature data always lead to higher prediction bias?

- Near-duplicate - Q232 (89.4%): Does insufficient feature selection always lead to high prediction bias?

### Cluster 212 (size 2)

**Retain - Q233:** Does adding more features always reduce prediction bias?

- Near-duplicate - Q239 (87.8%): Can adding more features reduce high prediction bias?

### Cluster 231 (size 2)

**Retain - Q256:** Does zero prediction bias guarantee the model is perfect?

- Near-duplicate - Q260 (86.1%): Does zero prediction bias mean my model is perfect?

### Cluster 240 (size 2)

**Retain - Q266:** How do one-vs-rest and sequential splitting strategies differ in practice?

- Near-duplicate - Q276 (76.5%): How do One-vs-Rest strategies compare to sequential splitting techniques?

### Cluster 256 (size 2)

**Retain - Q283:** What are some real-world examples of multi-label classification tasks?

- Near-duplicate - Q285 (96.0%): What are some real-world examples of multi-label tasks?

### Cluster 272 (size 2)

**Retain - Q300:** What are the key differences between supervised, unsupervised, and reinforcement learning?

- Duplicate - Q388 (100.0%): What are the key differences between supervised, unsupervised, and reinforcement learning?

### Cluster 273 (size 3)

**Retain - Q301:** How does feature engineering like normalization or binning improve model performance?

- Duplicate - Q375 (100.0%): How does feature engineering like normalization or binning improve model performance?
- Near-duplicate - Q376 (74.5%): How do binning and normalization improve model learning performance?

### Cluster 274 (size 2)

**Retain - Q302:** How do exploration functions balance rewards in reinforcement learning?

- Duplicate - Q389 (100.0%): How do exploration functions balance rewards in reinforcement learning?

### Cluster 275 (size 2)

**Retain - Q303:** What are the specific advantages of using model-based RL?

- Duplicate - Q390 (100.0%): What are the specific advantages of using model-based RL?

### Cluster 276 (size 2)

**Retain - Q304:** Can reinforcement learning handle very large state-action spaces?

- Duplicate - Q344 (100.0%): Can reinforcement learning handle very large state-action spaces?

### Cluster 277 (size 2)

**Retain - Q305:** How does a model’s complexity lead to overfitting?

- Duplicate - Q379 (100.0%): How does a model’s complexity lead to overfitting?

### Cluster 278 (size 2)

**Retain - Q306:** What is the benefit of feature crosses for linear models?

- Duplicate - Q366 (100.0%): What is the benefit of feature crosses for linear models?

### Cluster 279 (size 2)

**Retain - Q307:** Why would I choose embeddings over one-hot encoding for data?

- Duplicate - Q372 (100.0%): Why would I choose embeddings over one-hot encoding for data?

### Cluster 280 (size 2)

**Retain - Q308:** How do k-means and k-medoids differ in handling outliers?

- Duplicate - Q383 (100.0%): How do k-means and k-medoids differ in handling outliers?

### Cluster 281 (size 2)

**Retain - Q309:** Which clustering methods are best for identifying arbitrary-shaped clusters?

- Duplicate - Q391 (100.0%): Which clustering methods are best for identifying arbitrary-shaped clusters?

### Cluster 282 (size 2)

**Retain - Q310:** What are the scalability challenges for large-scale hierarchical clustering?

- Duplicate - Q392 (100.0%): What are the scalability challenges for large-scale hierarchical clustering?

### Cluster 283 (size 2)

**Retain - Q311:** How do model-based and model-free reinforcement learning differ?

- Duplicate - Q338 (100.0%): How do model-based and model-free reinforcement learning differ?

### Cluster 284 (size 2)

**Retain - Q312:** What are the advantages of using TD-Q learning?

- Duplicate - Q352 (100.0%): What are the advantages of using TD-Q learning?

### Cluster 285 (size 2)

**Retain - Q313:** How can genetic algorithms evolve agents in active learning?

- Duplicate - Q356 (100.0%): How can genetic algorithms evolve agents in active learning?

### Cluster 286 (size 2)

**Retain - Q314:** How does Adaptive Dynamic Programming speed up convergence in RL?

- Duplicate - Q349 (100.0%): How does Adaptive Dynamic Programming speed up convergence in RL?

### Cluster 287 (size 2)

**Retain - Q315:** Why do model-based methods struggle with large state spaces?

- Duplicate - Q340 (100.0%): Why do model-based methods struggle with large state spaces?

### Cluster 290 (size 2)

**Retain - Q318:** How do genetic algorithms evolve optimal agent policies?

- Duplicate - Q357 (100.0%): How do genetic algorithms evolve optimal agent policies?

### Cluster 291 (size 3)

**Retain - Q319:** How does the exploration function prevent getting stuck in local optima?

- Near-duplicate - Q331 (87.5%): How do exploration functions prevent an agent from settling for local optima?
- Near-duplicate - Q488 (80.8%): How does the exploration function prevent agents from getting stuck?

### Cluster 292 (size 2)

**Retain - Q320:** Can you explain how model-based RL handles large state spaces?

- Duplicate - Q341 (100.0%): Can you explain how model-based RL handles large state spaces?

### Cluster 293 (size 2)

**Retain - Q321:** What are the specific advantages of ADP over model-free methods?

- Duplicate - Q350 (100.0%): What are the specific advantages of ADP over model-free methods?

### Cluster 294 (size 2)

**Retain - Q322:** How do you define the number of categories for high-dimensional features?

- Duplicate - Q397 (100.0%): How do you define the number of categories for high-dimensional features?

### Cluster 295 (size 2)

**Retain - Q323:** Can linear models handle nonlinearities without using feature crosses?

- Duplicate - Q367 (100.0%): Can linear models handle nonlinearities without using feature crosses?

### Cluster 296 (size 2)

**Retain - Q324:** What are the risks of crossing two sparse features during engineering?

- Duplicate - Q398 (100.0%): What are the risks of crossing two sparse features during engineering?

### Cluster 297 (size 2)

**Retain - Q325:** How does the hashing trick compare to embeddings for dimensions?

- Duplicate - Q373 (100.0%): How does the hashing trick compare to embeddings for dimensions?

### Cluster 298 (size 2)

**Retain - Q326:** Can you explain the difference between direct and proxy labels?

- Duplicate - Q363 (100.0%): Can you explain the difference between direct and proxy labels?

### Cluster 299 (size 2)

**Retain - Q327:** What are the specific advantages of using a validation set?

- Duplicate - Q387 (100.0%): What are the specific advantages of using a validation set?

### Cluster 300 (size 2)

**Retain - Q328:** How do k-modes and k-prototypes expand the k-means algorithm?

- Duplicate - Q393 (100.0%): How do k-modes and k-prototypes expand the k-means algorithm?

### Cluster 301 (size 2)

**Retain - Q329:** What is the computational cost of the k-medoids PAM algorithm?

- Duplicate - Q394 (100.0%): What is the computational cost of the k-medoids PAM algorithm?

### Cluster 311 (size 2)

**Retain - Q343:** Can model-based RL handle high-dimensional categorical features effectively?

- Near-duplicate - Q438 (70.5%): How do embeddings help model-based RL handle high-dimensional features?

### Cluster 312 (size 2)

**Retain - Q345:** How do model-free methods handle large state spaces without models?

- Near-duplicate - Q422 (70.5%): How do model-based and model-free RL handle large state spaces?

### Cluster 319 (size 2)

**Retain - Q355:** What is the impact of a learning rate on TD convergence?

- Near-duplicate - Q491 (83.0%): How does the learning rate affect convergence in TD learning?

### Cluster 320 (size 2)

**Retain - Q358:** How do genetic algorithms differ from traditional RL exploration?

- Near-duplicate - Q361 (75.0%): How do genetic algorithms differ from traditional reinforcement learning methods?

### Cluster 342 (size 2)

**Retain - Q400:** How do I decide between deleting or imputing data?

- Near-duplicate - Q475 (77.8%): How can I decide between deleting or imputing missing values?

### Cluster 343 (size 2)

**Retain - Q401:** How can human bias impact the reliability of categorical data?

- Near-duplicate - Q497 (75.3%): How do human errors and bias affect categorical data reliability?

### Cluster 357 (size 3)

**Retain - Q415:** How does function approximation solve the problem of large spaces?

- Duplicate - Q416 (100.0%): How does function approximation solve the problem of large spaces?
- Near-duplicate - Q419 (85.7%): How does function approximation solve RL scalability for large spaces?

### Cluster 369 (size 3)

**Retain - Q430:** How do polynomial transforms enable linear models to handle nonlinearity?

- Duplicate - Q431 (100.0%): How do polynomial transforms enable linear models to handle nonlinearity?
- Near-duplicate - Q435 (96.8%): How do polynomial transforms enable linear models to handle nonlinearities?

### Cluster 384 (size 2)

**Retain - Q448:** How do embeddings reduce dimensions for high-dimensional categorical features?

- Duplicate - Q449 (100.0%): How do embeddings reduce dimensions for high-dimensional categorical features?

### Cluster 387 (size 2)

**Retain - Q452:** How do k-modes and k-prototypes differ in handling mixed data?

- Duplicate - Q453 (100.0%): How do k-modes and k-prototypes differ in handling mixed data?

### Cluster 399 (size 2)

**Retain - Q465:** When should I use mean versus median for data imputation?

- Duplicate - Q466 (100.0%): When should I use mean versus median for data imputation?

### Cluster 402 (size 2)

**Retain - Q469:** How does Z-score normalization differ from min-max scaling?

- Duplicate - Q470 (100.0%): How does Z-score normalization differ from min-max scaling?

### Cluster 408 (size 2)

**Retain - Q477:** How do Q-learning algorithms calculate the optimal agent policy?

- Duplicate - Q478 (100.0%): How do Q-learning algorithms calculate the optimal agent policy?

## 5. Retention Recommendations

- **Retain** 435 canonical questions, one per cluster.
- **Merge** 37 exact duplicates into their canonical question.
- **Consolidate** 36 reworded variants into their canonical question, keeping the more comprehensive phrasing.

A pruned question set of **435** questions therefore covers every concept in the source document without repeating an assessment item.

## 6. Coverage Gap

29 of the 484 answer headings in the source document are not followed by any answer text. These questions are asked by the paper but never answered, and they are listed here so the gap is explicit rather than implied.

- **Answer 118:** Can machine learning models predict future construction costs?
- **Answer 119:** Can traffic sensors and smartphones also be used for classification tasks?
- **Answer 120:** How are audio models further refined for specific tasks?
- **Answer 121:** Can speech models automatically improve low-quality audio recordings?
- **Answer 122:** How does number of bedrooms affect home price predictions?
- **Answer 123:** Can location data like zip code improve weather forecasting?
- **Answer 298:** How do you define the number of categories for high-dimensional features?
- **Answer 304:** How do k-modes and k-prototypes expand the k-means algorithm?
- **Answer 305:** What is the computational cost of the k-medoids PAM algorithm?
- **Answer 314:** How do model-based and model-free reinforcement learning differ?
- **Answer 316:** Why do model-based methods struggle with large state spaces?
- **Answer 317:** Can you explain how model-based RL handles large state spaces?
- **Answer 320:** Can reinforcement learning handle very large state-action spaces?
- **Answer 325:** How does Adaptive Dynamic Programming speed up convergence in RL?
- **Answer 326:** What are the specific advantages of ADP over model-free methods?
- **Answer 328:** What are the advantages of using TD-Q learning?
- **Answer 332:** How can genetic algorithms evolve agents in active learning?
- **Answer 342:** What is the benefit of feature crosses for linear models?
- **Answer 348:** Why would I choose embeddings over one-hot encoding for data?
- **Answer 349:** How does the hashing trick compare to embeddings for dimensions?
- **Answer 351:** How does feature engineering like normalization or binning improve model performance?
- **Answer 355:** How does a model’s complexity lead to overfitting?
- **Answer 359:** How do k-means and k-medoids differ in handling outliers?
- **Answer 363:** What are the specific advantages of using a validation set?
- **Answer 365:** How do exploration functions balance rewards in reinforcement learning?
- **Answer 366:** What are the specific advantages of using model-based RL?
- **Answer 367:** Which clustering methods are best for identifying arbitrary-shaped clusters?
- **Answer 368:** What are the scalability challenges for large-scale hierarchical clustering?
- **Answer 374:** What are the risks of crossing two sparse features during engineering?
