# Changelog

## 0.1.0 (2026-12-12)


### ⚠ BREAKING CHANGES

* Data Products per reference period, DCAT 3 series (#37, part 2) ([#93](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/93))
* Base Data and recalculation per reference period (#37, part 1) ([#92](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/92))

### Features

* Base Data and recalculation per reference period ([#37](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/37), part 1) ([#92](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/92)) ([4c78f9a](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4c78f9a770b08569f81d410f8902a2292c48052d))
* Data Products per reference period, DCAT 3 series ([#37](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/37), part 2) ([#93](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/93)) ([9592538](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/95925384e133611338ef1bdd3529de23e7859ff8))
* **domain:** Base Data producers declare their update frequency ([#145](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/145)) ([47b9e02](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/47b9e021459248d7129fb48214a33294187d379f))
* **domain:** control-plane events carry only the version's key ([#136](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/136)) ([45942fb](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/45942fb478bbc2cb5924b781dc358b822f3d4e6d))
* **infrastructure:** declare the Kafka topology; broker auto-creation off ([#143](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/143)) ([f109b8d](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/f109b8d2660f0bfb3a23011f8dc89a89bbd19cff))
* **schemas:** classify each new schema version by what it breaks, in CI ([#150](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/150)) ([17b20cb](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/17b20cb8eea505a08b6f02e819535bee0f5efd26))
* **standards:** completeness, validity and the policy's dct:identifier in the DCAT projection ([#164](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/164)) ([53610d2](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/53610d2814614dc912d6c328dee470705071750a))
* **standards:** control-plane messages as structured CloudEvents ([#137](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/137)) ([a5f44a5](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/a5f44a5a536da35ee58c21fc8632f12774d82139))
* **standards:** events name their schema; readers between planes are open ([#151](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/151)) ([4bbd22f](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4bbd22fcbca0e3d8237c2ac58d85b2eabed64a1e))
* **standards:** publish the platform's JSON Schemas, checked in CI ([#149](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/149)) ([20f37a3](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/20f37a3b7b815647b3d966f498d104475da278ea))
* **standards:** the DCAT 3 profile as DCTAP, documented and checked against every version ([#165](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/165)) ([b056841](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/b056841c5667b8315fde11498b4c363b65845f36))
* **standards:** the project's own w3id.org namespace, before 0.1.0 ([#158](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/158)) ([66b7287](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/66b72879f2412484b858c827fc1b66ebaa9dbb81))
* **standards:** the vocabulary document, deployed to GitHub Pages ([#159](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/159)) ([3b21b1b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/3b21b1b510116179bcabfac94952a593caa1a644))


### Bug Fixes

* **application:** version the business-rule registry by (rule_id, rule_version) ([#75](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/75)) ([78ac818](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/78ac81854ac73f207c64b23cf6534f087bbd2c7c))
* **ci:** release PRs get CI from the maintainer's approval, not a dispatch ([#87](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/87)) ([a7f9983](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/a7f9983e8b2f778bed6e8c0d176404232dc0f781))
* **infrastructure:** no consumption view shows a restricted asset's data ([#118](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/118)) ([c9462c6](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/c9462c662a985464ff3030929b9d6f1606df8da2))
* **observability:** datamesh_asset_version is per reference period ([#128](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/128)) ([d0e9746](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/d0e9746b94e574177b965679ce8e4f3e81af70c9))
* **orchestrator:** retry a failed event in place, never commit past it ([#78](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/78)) ([a7e75d2](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/a7e75d24cc88a67f927918e423c18da09adaab1b))
* **standards:** normalize dcat:endpointURL like every other identifier ([#122](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/122)) ([538ec2e](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/538ec2e1df54907357bc79f9432c52429f674ffb))
* **standards:** on_demand is the EU frequency AS_NEEDED, and every edp: value is declared ([#162](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/162)) ([d10d19e](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/d10d19ed8bb787d33200a4532d77bf04c72c18bc))
* **standards:** the JSON-LD context declares every key a payload carries ([#108](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/108)) ([4e66a31](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4e66a31c4432005eacffc34c5aa5c420b9351bba))


### Code Refactoring

* **scripts:** wait on events, never a sleep loop; merge by auto-merge ([#144](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/144)) ([24d63d6](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/24d63d6ce2fe520fa96fb546db8fc8bd8f3f8264))


### Documentation

* **adr:** ADR 0004, a standard for each metadata concern ([#135](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/135)) ([8a58846](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/8a5884604c43b44c4468e0dc4ffeaaf994a21d41))
* **adr:** ADR 0007 supersedes ADR 0004, and makes the descriptors a DCAT 3 profile ([#163](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/163)) ([4a7ce38](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4a7ce38496bb2b02577502312f28471fb21a6646))
* **adr:** ADR 0008, the record changes only forward ([#170](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/170)) ([582fd66](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/582fd66339abf85973dee1e8075f7ce4ca3ee956))
* **adr:** data products per reference period (ADR 0003) ([#68](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/68)) ([134d217](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/134d217d396e22efa7fea2956cb07e37240fd903))
* **adr:** schema compatibility and identity, decided before any schema ([#148](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/148)) ([d191a24](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/d191a2455e2bda8da8be512e135cc585e346c7f3))
* ARCHITECTURE.md, ADRs 0001-0002 and CLAUDE.md refresh ([#62](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/62)) ([8a0950b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/8a0950b531d10c77e8d28c8674569c24d8d293d6))
* DEPLOYMENT.md, moved out of the README ([#89](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/89)) ([b3e0436](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/b3e04364848247a8cc7767e0ca901c4a37e88a7d))
* **findings:** findings in their own home, F-001, and the thesis map ([#172](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/172)) ([bc81ebf](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/bc81ebff68456649e3c2a28f9367358e5c833f69))
* METADATA_STANDARDS.md, how the metadata maps onto standards ([#111](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/111)) ([18998dd](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/18998dd4b804ff9f71660717ec130bd45427c46b))
* OBSERVABILITY.md out of the README ([#116](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/116)) ([890c057](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/890c057a22cd22f17d0369c7d498739d3c4beffa))
* **plan:** session-state protocol (PLAN.md, /resume, /handoff) ([#56](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/56)) ([746ced5](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/746ced512cc7ec3ef5f38c42a14db6539fb1aef1))
* **plan:** Zenodo now, without holding 0.1.0 (R8); the w3id draft checked (R7) ([#175](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/175)) ([07f4b8b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/07f4b8b6d6606f79f926695793e797e5605bdc0e))
* **repo:** CONTRIBUTING, SECURITY, NOTICE, CODEOWNERS and templates ([#59](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/59)) ([cd25765](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/cd2576502a3e57a8cf0e2daa69f127dbf64a9bcb))
* **repo:** conventions cite their defining authority ([#106](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/106)) ([78d31ea](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/78d31ea60a46f823dc85bdbe660780bb4812549f))
* **repo:** merge-time PLAN.md state and continuous handoff ([#70](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/70)) ([a802bbe](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/a802bbe4728924584bfa872eecd0647f7d7e4edc))
* TESTING and DEPENDENCIES; coverage gate raised to 43% ([#88](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/88)) ([12df4b1](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/12df4b195cf5ebee12559a48cb098c6df6b3bc32))
* the divergence log in force, generated from the log and checked ([#174](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/174)) ([db5202d](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/db5202d9e10f47c28393b4203302ada8101e7ab0))
* the README as an entry point, docs/README.md as the hub ([#117](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/117)) ([cd16372](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/cd163725428e640506300bd24ebb7f662414641b))
* **thesis:** open the divergence log with the baseline entries ([#61](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/61)) ([5b07c85](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/5b07c8561e46a7b46aa3804e2c7fdc02209719fd))
* **thesis:** track the qualification and distill DISSERTATION_CONTEXT.md ([#60](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/60)) ([239b62e](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/239b62e541026647b6d8bbbe0408a5b1398cd1f1))
* WALKTHROUGH.md and API.md out of the README ([#112](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/112)) ([0463a9b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/0463a9b3dfe1edaee89a07b0980728fd2b042264))


### Tests

* **architecture:** no read path bypasses the model ([#160](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/160)) ([9628fcf](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/9628fcf61fe26a768ffc1a28f89e0b6f0abee0b2))
* **architecture:** the layering and plane rules as checks on the import graph ([#127](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/127)) ([e3a1a36](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/e3a1a36b11f35bb6543d85fb4e08bf5c109da628))
* **catalog:** the publication plane's routes, in-process against Postgres ([#129](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/129)) ([f813cbf](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/f813cbf0eb156aa8e54a9f5e0aad224118811b99))
* **domain:** unit tests for the metadata model, events and the GDP rule ([#74](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/74)) ([5dcb6a0](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/5dcb6a0285b0a9b4ccf195bd0aa4bfe490b52e98))
* **e2e:** §5.3's retroactive correction as one ordered scenario ([#94](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/94)) ([92d278a](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/92d278aada752eafab5881f3e53bf150d62609e5))
* **e2e:** a revised reading propagates to GDP through the three planes ([#79](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/79)) ([2c4a800](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/2c4a8005694dd471d5387d635f6ab7d6c741e60b))
* **e2e:** wait on the control plane's events, never poll ([#147](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/147)) ([0ebb5bb](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/0ebb5bbebbf198a7b4a226eb3220ef1919b976ed))
* **integration:** Postgres and Kafka via testcontainers ([#77](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/77)) ([03794f6](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/03794f64442de7caafb4861e67aa98c875af811e))
* pytest scaffold with a coverage gate ([#72](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/72)) ([1cc7695](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/1cc7695d00623ad1d7b1689eada3033249dbb89f))
* **standards:** every term published is defined in its vocabulary ([#131](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/131)) ([6af3844](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/6af38447daa7ee9068e4dccbf5ef4c2a405a1283))
* **standards:** OpenLineage events validate against the spec's JSON Schemas ([#132](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/132)) ([b49dd1b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/b49dd1b3658957c51262fc4e6514496aef6d43e8))
* **standards:** the projections' unchecked claims, and the survivors triaged ([#125](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/125)) ([4818dcc](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4818dcc01482a686f5409e64a1a01b5bfaf5063c))


### Continuous Integration

* Dependabot security updates, Scorecard and badges; CodeQL stays on default setup ([#84](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/84)) ([f95234f](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/f95234fdf01deccb91febedf07a7a6cea4972bfe))
* docs job with markdownlint and lychee, required through ok ([#81](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/81)) ([79991c1](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/79991c14635ddb65d04177f81169fff8fcb38bda))
* **docs:** the link check no longer fails on the Scorecard badge API ([#139](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/139)) ([c2ced32](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/c2ced3239d307e168e22b5edab98c6a9ef30777e))
* **docs:** the link checker verifies anchors ([#105](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/105)) ([63c21fa](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/63c21fa45ea5f038a7070e393746ac2123b75e83))
* fail when docs/PLAN.md disagrees with GitHub issue and PR state ([#73](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/73)) ([9b213a8](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/9b213a884a309c198a63051a7184ec2d9a60f448))
* gate coverage per architectural layer, not as one total ([#120](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/120)) ([f00e12c](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/f00e12c86da5b1b8981d49ff421972c7482edf88))
* leave the architecture tests out of mutmut's runs ([#130](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/130)) ([5265b1d](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/5265b1d5198c0e2cf6dbea025e4813150b3c91c5))
* minimal CI gate with the ok check ([#57](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/57)) ([c2f0d1e](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/c2f0d1e74a96c3b85017e568c81cb77864bfceff))
* mutation testing, with the baseline score per module ([#121](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/121)) ([574d30d](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/574d30dfcc2a8316a8b51cc45f4a9e3940d0359c))
* **plan:** never name a release PR in PLAN.md ([#146](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/146)) ([b0896e5](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/b0896e54d015cf38e978452562997ce49f7d4b99))
* pre-commit hooks and a full-history gitleaks scan, required through ok ([#82](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/82)) ([8e14dea](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/8e14deaebb90d0f77e42baff11e5e854b409fc81))
* **record:** accepted ADRs and the divergence log change only forward ([#171](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/171)) ([136089d](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/136089da295f16be76b6017bddafae724e7c09da))
* release-please on main, with release PRs checked like main ([#85](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/85)) ([d940460](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/d940460fa240253d6c7287f14189c1d9fb50f9fe))
* **release:** the release notes show tests and CI ([#154](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/154)) ([2c5662f](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/2c5662f0d3b1201ed2adf8274893e0ac65d3e07d))
* test on Python 3.12 as well as 3.14 ([#80](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/80)) ([c4a5262](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/c4a526225a27de6722e507cd52116db2d42308d9))
* validate the published standard documents in the e2e job ([#126](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/126)) ([253327b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/253327b02cddd635f045ca64f2bb52294a142fb7))


### Build System

* **deps:** Bump anyio from 4.14.1 to 4.14.2 ([#2](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/2)) ([b3dbe42](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/b3dbe4286f18bf8db2eac4094d9d725b9c25de17))
* **deps:** Bump certifi from 2026.7.22 to 2026.10.18 ([#1](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/1)) ([1cb6424](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/1cb6424abc2938b3242ff537c24d5e1c6d120d12))
* **docker:** build the image from uv.lock ([#76](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/76)) ([4f04fe4](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/4f04fe4d9fc4ac64f13775cb982c2eec66339e8b))


### Miscellaneous Chores

* **deps:** M1 dependency pass ([#91](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/91)) ([5316a7a](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/5316a7a2f7b331ff76b39a6c073308890c44b33f))
* **docs:** drop generated documentation, English docs index ([#69](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/69)) ([ae640be](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/ae640becc934eaf8542748b211ec0fd9402a7ec4))
* **repo:** /resume loads only the context it needs ([#161](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/161)) ([7dda59b](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/7dda59bb48fdc71d7320e3f7ad5ee27d3a22226c))
* **repo:** repository hygiene ([#58](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/58)) ([a9ada3c](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/a9ada3c14b644c1a54befc02b6aa7f055ca433a4))
* ruff format, broader ruff rules, mypy strict for scripts ([#71](https://github.com/Thales-Lobo/event-driven-data-product-architecture/issues/71)) ([542f4d2](https://github.com/Thales-Lobo/event-driven-data-product-architecture/commit/542f4d2b47537840db51217fc4dac7fbf12aa5c3))
