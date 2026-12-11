from careerlab.cli import build_parser


def test_score_usa_v1_2_por_padrao() -> None:
    parser = build_parser()
    args = parser.parse_args(["score", "--job", "vaga.json"])

    assert args.engine == "v1.2"
