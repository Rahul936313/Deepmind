"""Official course and lab index.

Paths match the public google-deepmind/ai-foundations repository.
Notebook bodies are not copied into this application.
"""

from __future__ import annotations

from dataclasses import dataclass

REPO_URL = "https://github.com/google-deepmind/ai-foundations"
SKILLS_PATH_URL = "https://www.skills.google/paths/3135"

COURSES: tuple[tuple[int, str], ...] = (
    (1, "Build Your Own Small Language Model"),
    (2, "Represent Your Language Data"),
    (3, "Design and Train Neural Networks"),
    (4, "Discover the Transformer Architecture"),
    (5, "Finetune Your Model"),
    (6, "Align Your Model"),
    (7, "Accelerate Your Model"),
    (8, "Capstone: Develop Your Model for Real-World Impact"),
)

NOTEBOOKS: tuple[str, ...] = (
    "course_1/gdm_lab_1_1_create_your_own_probability_distribution.ipynb",
    "course_1/gdm_lab_1_2_experiment_with_n_gram_models.ipynb",
    "course_1/gdm_lab_1_3_compare_n_gram_models_and_transformer_language_models.ipynb",
    "course_1/gdm_lab_1_4_prepare_the_dataset_for_training_a_slm.ipynb",
    "course_1/gdm_lab_1_5_train_your_own_small_language_model.ipynb",
    "course_2/gdm_lab_2_1_preprocess_data.ipynb",
    "course_2/gdm_lab_2_2_tokenize_texts_into_characters_and_words.ipynb",
    "course_2/gdm_lab_2_3_tokenize_texts_into_subword_tokens.ipynb",
    "course_2/gdm_lab_2_4_implement_a_bpe_tokenizer.ipynb",
    "course_2/gdm_lab_2_5_experiment_with_embeddings.ipynb",
    "course_2/gdm_lab_2_6_train_an_slm_with_your_bpe_tokenizer.ipynb",
    "course_3/gdm_lab_3_1_distinguish_between_signal_and_noise.ipynb",
    "course_3/gdm_lab_3_2_make_predictions_with_a_single_layer_neural_network.ipynb",
    "course_3/gdm_lab_3_3_separate_more_complex_data.ipynb",
    "course_3/gdm_lab_3_4_design_your_own_mlp.ipynb",
    "course_3/gdm_lab_3_5_tune_hyperparameters.ipynb",
    "course_3/gdm_lab_3_6_mitigate_overfitting.ipynb",
    "course_3/gdm_lab_3_7_gradients.ipynb",
    "course_3/gdm_lab_3_8_train_your_model_with_keras.ipynb",
    "course_4/gdm_lab_4_1_attention_visualization.ipynb",
    "course_4/gdm_lab_4_2_implement_attention_equation.ipynb",
    "course_4/gdm_lab_4_3_implement_attention_equation_2.ipynb",
    "course_4/gdm_lab_4_4_positional_embeddings.ipynb",
    "course_4/gdm_lab_4_5_reflection_on_trainable_parameters.ipynb",
    "course_5/gdm_lab_5_1_prompt_your_slm_with_questions.ipynb",
    "course_5/gdm_lab_5_2_format_text_for_turn_based_dialogue.ipynb",
    "course_5/gdm_lab_5_3_fine_tune_all_parameters_of_your_slm.ipynb",
    "course_5/gdm_lab_5_4_full_parameter_fine_tuning_of_gemma.ipynb",
    "course_5/gdm_lab_5_5_implement_lora_for_parameter_efficient_fine_tuning.ipynb",
    "course_5/gdm_lab_5_6_fine_tune_gemma_with_lora.ipynb",
    "course_7/gdm_lab_7_1_compare_models_of_different_sizes.ipynb",
    "course_7/gdm_lab_7_2_estimate_training_flops.ipynb",
    "course_7/gdm_lab_7_3_hitting_a_wall.ipynb",
    "course_7/gdm_lab_7_4_estimate_gpu_memory.ipynb",
    "course_7/gdm_lab_7_5_fine_tune_a_model_with_bfloat16.ipynb",
    "course_7/gdm_lab_7_6_apply_gradient_accumulation.ipynb",
    "course_8/gdm_lab_8_1_classification_worked_example.ipynb",
    "course_8/gdm_lab_8_2_classification_stage_2_prepare_your_data_for_building_your_model.ipynb",
    "course_8/gdm_lab_8_3_classification_stage_3_train_and_evaluate_your_model.ipynb",
    "course_8/gdm_lab_8_4_summarization_worked_example.ipynb",
    "course_8/gdm_lab_8_5_summarization_stage_2_prepare_your_data_for_building_your_model.ipynb",
    "course_8/gdm_lab_8_6_summarization_stage_3_train_and_evaluate_your_model.ipynb",
    "course_8/gdm_lab_8_7_conversation_worked_example.ipynb",
    "course_8/gdm_lab_8_8_conversation_stage_2_prepare_your_data_for_building_your_model.ipynb",
    "course_8/gdm_lab_8_9_conversation_stage_3_train_and_evaluate_your_model.ipynb",
)

MODULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ai_foundations/ngram/model.py", ("n-gram", "ngram", "probability")),
    ("ai_foundations/tokenization/bpe_tokenizer.py", ("bpe", "tokenizer", "subword")),
    ("ai_foundations/tokenization/bpe_arabic_tokenizer.py", ("arabic", "bpe", "tokenizer")),
    ("ai_foundations/machine_learning/mlp.py", ("mlp", "perceptron", "neural")),
    ("ai_foundations/attention/attention.py", ("attention", "qkv")),
    ("ai_foundations/attention/modules.py", ("attention", "gemma")),
    ("ai_foundations/transformers/layers.py", ("transformer", "layer")),
    ("ai_foundations/training/model.py", ("training", "train")),
    ("ai_foundations/training/losses.py", ("loss", "training")),
    ("ai_foundations/generation/gemma.py", ("gemma", "generation")),
    ("ai_foundations/formatting/format_qa.py", ("dialogue", "format", "question")),
    ("ai_foundations/embeddings/plot_embeddings_tsne.py", ("embedding", "tsne")),
    ("ai_foundations/visualizations/attention_visualization.py", ("attention", "visual")),
)


@dataclass(frozen=True)
class Resource:
    course_number: int | None
    title: str
    path: str
    url: str
    kind: str


def _title_from_notebook(path: str) -> str:
    name = path.rsplit("/", 1)[-1].removesuffix(".ipynb")
    name = name.removeprefix("gdm_lab_")
    return name.replace("_", " ")


def _course_number(path: str) -> int | None:
    head = path.split("/", 1)[0]
    if head.startswith("course_"):
        return int(head.split("_", 1)[1])
    return None


def all_resources() -> list[Resource]:
    items = [
        Resource(
            course_number=_course_number(path),
            title=_title_from_notebook(path),
            path=path,
            url=f"{REPO_URL}/blob/main/{path}",
            kind="notebook",
        )
        for path in NOTEBOOKS
    ]
    items.extend(
        Resource(
            course_number=None,
            title=path.rsplit("/", 1)[-1],
            path=path,
            url=f"{REPO_URL}/blob/main/{path}",
            kind="module",
        )
        for path, _keywords in MODULES
    )
    return items


def match_resources(query: str, limit: int = 3) -> list[Resource]:
    tokens = {part for part in _normalize(query).split() if len(part) > 2}
    ranked: list[tuple[int, Resource]] = []
    for resource in all_resources():
        haystack = _normalize(f"{resource.title} {resource.path}")
        score = sum(1 for token in tokens if token in haystack)
        if resource.kind == "module":
            keywords = dict(MODULES).get(resource.path, ())
            score += sum(3 for keyword in keywords if keyword in query.lower())
        if score:
            ranked.append((score, resource))
    ranked.sort(key=lambda item: (-item[0], item[1].path))
    return [resource for _score, resource in ranked[:limit]]


def _normalize(value: str) -> str:
    return value.lower().replace("-", " ").replace("_", " ").replace(".", " ")
