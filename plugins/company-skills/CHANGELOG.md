# Changelog

release-please writes an entry here for each release. The entries for releases before it ran hold only the upgrade notes that used to be in the README.

## [0.36.1](https://github.com/cipherstash/skills/compare/v0.36.0...v0.36.1) (2027-01-02)


### Bug Fixes

* **implement-tickets:** account for surviving worktrees on resume ([#622](https://github.com/cipherstash/skills/issues/622)) ([d94ddf9](https://github.com/cipherstash/skills/commit/d94ddf9d5917f231d426fc8da93ac95ec4f948d4))
* **implement-tickets:** carry partial child outcomes into ticket reports ([#605](https://github.com/cipherstash/skills/issues/605)) ([74d9f20](https://github.com/cipherstash/skills/commit/74d9f209a83951bce7f509714faf8b52318d6d2b))
* **implement-tickets:** collect builds during review ([#596](https://github.com/cipherstash/skills/issues/596)) ([94ddbe2](https://github.com/cipherstash/skills/commit/94ddbe2d62d1c9ee982287895dfca2a360af63ac))
* **implement-tickets:** define run scratch ownership ([#603](https://github.com/cipherstash/skills/issues/603)) ([4696971](https://github.com/cipherstash/skills/commit/46969716dc4d9497d934274de4f74061546d7fcc))
* **implement-tickets:** reconcile every child report on resume ([#629](https://github.com/cipherstash/skills/issues/629)) ([af993f6](https://github.com/cipherstash/skills/commit/af993f6db8dc716b43a6c1cae583f1b686803926))
* **review-audit:** preserve confirmed findings while decisions are pending ([#627](https://github.com/cipherstash/skills/issues/627)) ([8a01096](https://github.com/cipherstash/skills/commit/8a01096081546db8bb6479354c7caa9dc9f7fbee))
* **review-fix-loop:** cap outstanding reviews at the post-push deadline ([#621](https://github.com/cipherstash/skills/issues/621)) ([0768785](https://github.com/cipherstash/skills/commit/0768785cdd4385d7a15fa41fe5dc1424262c2a52))
* **review-fix-loop:** give explicit resumes a fresh run identity ([#630](https://github.com/cipherstash/skills/issues/630)) ([3620c7a](https://github.com/cipherstash/skills/commit/3620c7add6cd15c6994869faaec07df59da76723))
* **review-fix-loop:** preserve round limits when resuming interrupted work ([#606](https://github.com/cipherstash/skills/issues/606)) ([9012211](https://github.com/cipherstash/skills/commit/90122116eb085c254c09466ee4f63a7ecac280e8))
* **review-fix-loop:** stop recording benchmark data on every run ([#610](https://github.com/cipherstash/skills/issues/610)) ([c59c237](https://github.com/cipherstash/skills/commit/c59c237485f83dfb783da913b27087d3db8863b6))
* **review-fix-loop:** time a review from the event that triggered it ([#613](https://github.com/cipherstash/skills/issues/613)) ([02f0266](https://github.com/cipherstash/skills/commit/02f026630de8a051127a15b910cf907fd3b8d774))
* **review-fix-loop:** verify requested stack dependencies ([#597](https://github.com/cipherstash/skills/issues/597)) ([a2d8c97](https://github.com/cipherstash/skills/commit/a2d8c97d8eaf65cbeebb126e4dc381309742c54a))
* **review-pr:** pin review reuse to the base and head ([#604](https://github.com/cipherstash/skills/issues/604)) ([56c5b9e](https://github.com/cipherstash/skills/commit/56c5b9e9d86f63ca77c8c93605afee2363205bb9))
* **run-report:** keep run logs private from the first entry ([#626](https://github.com/cipherstash/skills/issues/626)) ([1e1108a](https://github.com/cipherstash/skills/commit/1e1108a41d9e261f089dad9cb95f780cc1085358))

## [0.36.0](https://github.com/cipherstash/skills/compare/v0.35.0...v0.36.0) (2026-12-24)


### Features

* add a shared security reviewer ([#571](https://github.com/cipherstash/skills/issues/571)) ([6395b65](https://github.com/cipherstash/skills/commit/6395b65b4cec4f00aa271a96c9c0767e602824bf))
* **review-audit:** settle a posted question with a decision supplied to the run ([#585](https://github.com/cipherstash/skills/issues/585)) ([230c9f0](https://github.com/cipherstash/skills/commit/230c9f0ada84c663ce356f622f2d07887696b1b7))
* **review-correctness:** trace regressions in pinned comparisons ([#572](https://github.com/cipherstash/skills/issues/572)) ([0e9c619](https://github.com/cipherstash/skills/commit/0e9c619469b100848a345d3f0e6acdc47e966cf5))
* **review-fix-loop:** measure rounds and share report data ([#511](https://github.com/cipherstash/skills/issues/511)) ([3b9d938](https://github.com/cipherstash/skills/commit/3b9d938e94e57eb65fba141c7ef5e5ea2ddcb34e))
* **review-pr:** assign shared reviewers to pinned worktrees ([#573](https://github.com/cipherstash/skills/issues/573)) ([d405123](https://github.com/cipherstash/skills/commit/d405123f77a1b538f660e6a9156bcd361bee94ca))


### Bug Fixes

* **review-audit:** settle fileless grouping, audit record shape and two behavior cases ([#560](https://github.com/cipherstash/skills/issues/560)) ([47ab402](https://github.com/cipherstash/skills/commit/47ab402fae2c2d96228781db6275d3583b9ba220))
* **review-audit:** verify reply sources and trusted answers ([#590](https://github.com/cipherstash/skills/issues/590)) ([978c955](https://github.com/cipherstash/skills/commit/978c95574c38c0328d7f0dbb71d944b5e26c66c7))
* **review-pr:** accept a stack's closing lines on its bottom PR ([#595](https://github.com/cipherstash/skills/issues/595)) ([a51ce1e](https://github.com/cipherstash/skills/commit/a51ce1e1b7361f9dd19b66ecd0b18d852910b763))
* **review-pr:** check pull requests that only reference their issue ([#600](https://github.com/cipherstash/skills/issues/600)) ([19b47c8](https://github.com/cipherstash/skills/commit/19b47c8ef162b7a21d66de9ed90022e8a4b1c2e1))
* **review-pr:** give a run that stops before any review the status `not reviewed` ([#544](https://github.com/cipherstash/skills/issues/544)) ([88dfd00](https://github.com/cipherstash/skills/commit/88dfd00f691dc3deb74aedb3a509f214b2f15078))
* **review:** accept verdicts after every delegate and report untested code ([#601](https://github.com/cipherstash/skills/issues/601)) ([7804882](https://github.com/cipherstash/skills/commit/7804882439a663ffe7376effeec523d22b731ce7))
* **using-github:** document cloud review resolver attribution ([#594](https://github.com/cipherstash/skills/issues/594)) ([6cbbfc7](https://github.com/cipherstash/skills/commit/6cbbfc7280c09b3c39b78c7f48cbf4240d953a78))
* **using-github:** fetch into a ref of the call's own, not FETCH_HEAD ([#559](https://github.com/cipherstash/skills/issues/559)) ([6f34bad](https://github.com/cipherstash/skills/commit/6f34badef03bfda3e3ccac91de5fdb6ecd4c776a))
* wait for every verification agent before checking verdicts ([#582](https://github.com/cipherstash/skills/issues/582)) ([8b67e08](https://github.com/cipherstash/skills/commit/8b67e0873eaef3e02719b42cb5f61f9947ce8e5f))

## [0.35.0](https://github.com/cipherstash/skills/compare/v0.34.0...v0.35.0) (2026-12-23)


### Features

* **generic-review:** review changes across languages ([#577](https://github.com/cipherstash/skills/issues/577)) ([5b7dea0](https://github.com/cipherstash/skills/commit/5b7dea0c871ff6dadf97b7bbdb5ac5eea6a89e0f))
* **implement-tickets:** launch Orca workers on the assigned branch ([#518](https://github.com/cipherstash/skills/issues/518)) ([ad7330d](https://github.com/cipherstash/skills/commit/ad7330d7505bd3f4fab7df19df9e8757fc8ab4ae))
* **review-audit:** accept prepared inputs and verify small ledgers inline ([#536](https://github.com/cipherstash/skills/issues/536)) ([ed3e00a](https://github.com/cipherstash/skills/commit/ed3e00aae7f2d80fb54eff3f0482b037162bc906))
* **review-fix-loop:** publish a round with one command ([#540](https://github.com/cipherstash/skills/issues/540)) ([2a87552](https://github.com/cipherstash/skills/commit/2a87552c4f589fbf715833b1253231080815d121))
* **review-fix-loop:** run setup as one preflight command ([#538](https://github.com/cipherstash/skills/issues/538)) ([afd7643](https://github.com/cipherstash/skills/commit/afd76436848d904770c11b444d41149ecdacdd80))
* **review-fix-loop:** wait for CI with one bounded foreground command ([#537](https://github.com/cipherstash/skills/issues/537)) ([a70bcca](https://github.com/cipherstash/skills/commit/a70bcca64590b4ef41186af7cf4bf41584619f63))
* **review-pr:** route languages without a specialist ([#578](https://github.com/cipherstash/skills/issues/578)) ([3f4e743](https://github.com/cipherstash/skills/commit/3f4e7437f5912db361cfe26f795ba9676ddf5229))


### Bug Fixes

* **review-audit:** inspect replies on resolved threads ([#526](https://github.com/cipherstash/skills/issues/526)) ([23a87d1](https://github.com/cipherstash/skills/commit/23a87d10c1a95eb38161de9d57defb524844654e))
* **review-audit:** leave a non-change answer to a posted question to a person ([#530](https://github.com/cipherstash/skills/issues/530)) ([5739153](https://github.com/cipherstash/skills/commit/573915315ad718fbc50d244083d5596961180ffc))
* **review-pr:** judge a reused review by its request and check its replies ([#446](https://github.com/cipherstash/skills/issues/446)) ([#539](https://github.com/cipherstash/skills/issues/539)) ([d2d7bc9](https://github.com/cipherstash/skills/commit/d2d7bc98b2a1ddc219376f78aa2cd03fcbd44c9d))
* **review-pr:** wait for gap reviews and preserve completed outcomes ([#527](https://github.com/cipherstash/skills/issues/527)) ([d9f707e](https://github.com/cipherstash/skills/commit/d9f707ed0ac33f4e933662bac66ba39d899f9a6b))
* **review:** account for fileless findings and retry unsupported verdicts ([#525](https://github.com/cipherstash/skills/issues/525)) ([2f98a20](https://github.com/cipherstash/skills/commit/2f98a204d433fed5a776ce0dcedd122779022d72))
* **review:** verify test gaps and conventions against evidence ([#528](https://github.com/cipherstash/skills/issues/528)) ([e99d858](https://github.com/cipherstash/skills/commit/e99d8588f88b199e1d257525fbf4dc0299483f1a))
* **run-report:** count delivery failures only when all methods fail ([#497](https://github.com/cipherstash/skills/issues/497)) ([67f6b0c](https://github.com/cipherstash/skills/commit/67f6b0ce1080b4413dc35c48f0356723e507daca))

## [0.34.0](https://github.com/cipherstash/skills/compare/v0.33.0...v0.34.0) (2026-12-18)


### Features

* **review-audit:** reuse verified findings on unchanged snapshots ([#513](https://github.com/cipherstash/skills/issues/513)) ([5c639bd](https://github.com/cipherstash/skills/commit/5c639bdc931e59191735550ac279e5b15a33218c))
* **review-fix-loop:** audit pushed fixes while checks run ([#514](https://github.com/cipherstash/skills/issues/514)) ([d5cb67d](https://github.com/cipherstash/skills/commit/d5cb67dd470cda84862f1b68038333b3148841c9))
* **review-fix-loop:** reuse the audit checkout for fixes ([#512](https://github.com/cipherstash/skills/issues/512)) ([b4b7260](https://github.com/cipherstash/skills/commit/b4b7260c8d988f32a384354ee7ff458403242a54))
* **review-fix:** reuse workers after verification ([#510](https://github.com/cipherstash/skills/issues/510)) ([a67ad71](https://github.com/cipherstash/skills/commit/a67ad71f504c8bf1a4bda7d008a52b94948ce768))


### Bug Fixes

* **filing-github-issues:** drop the both-sides promise where no back-link is posted ([#488](https://github.com/cipherstash/skills/issues/488)) ([afb1e42](https://github.com/cipherstash/skills/commit/afb1e42096b6efc8e13167731a2af0f6ddad7b9e)), closes [#461](https://github.com/cipherstash/skills/issues/461)
* **github:** use the planned base for issue closure when drafting a PR ([#485](https://github.com/cipherstash/skills/issues/485)) ([65ceafc](https://github.com/cipherstash/skills/commit/65ceafcff9aff4ae05f0041eae751ff8dc43f76b))
* **implement-tickets:** reuse assigned Orca worktrees and preserve plans when Git cannot write ([#491](https://github.com/cipherstash/skills/issues/491)) ([d2ccc73](https://github.com/cipherstash/skills/commit/d2ccc73e89a6ddb0d5ef7d63bac1946fbeb19a19))
* **implement-tickets:** verify CI after description edits ([#508](https://github.com/cipherstash/skills/issues/508)) ([54448f5](https://github.com/cipherstash/skills/commit/54448f521ed764f73a56e767c86c3054278894c0))
* **review-audit:** keep verify delegates from running code or following comments ([#475](https://github.com/cipherstash/skills/issues/475)) ([5e5d1c8](https://github.com/cipherstash/skills/commit/5e5d1c86494cc8596399dd399b3a9846b4a2f660))
* **review-cross-check:** keep verifiers from running the change's code ([#474](https://github.com/cipherstash/skills/issues/474)) ([7076760](https://github.com/cipherstash/skills/commit/7076760bf452cdcbeaa4405e49fe354492982377))
* **review-fix-loop:** preserve literal Markdown in summaries and replies ([#502](https://github.com/cipherstash/skills/issues/502)) ([94ac3b9](https://github.com/cipherstash/skills/commit/94ac3b9af8538b431fa88dcfa6ece99e88bb29d0))
* **review:** share verifier dispatch rules and preserve agent limits ([#476](https://github.com/cipherstash/skills/issues/476)) ([85b90e1](https://github.com/cipherstash/skills/commit/85b90e1adc476979351bfff8c010b955212aa4c8))
* **run-report:** allow verified minor recoveries to succeed ([#501](https://github.com/cipherstash/skills/issues/501)) ([9fa1960](https://github.com/cipherstash/skills/commit/9fa1960a631122c7fb8600415e80c0a7ddf69114))
* **skills:** share one set of GitHub wording rules across filing, linking and PR authoring ([#473](https://github.com/cipherstash/skills/issues/473)) ([d6da065](https://github.com/cipherstash/skills/commit/d6da06545dbde9459ffedf78635b78c891f3668e))
* **typescript-review:** keep reviewed paths inside the checkout ([#459](https://github.com/cipherstash/skills/issues/459)) ([2bbcfe6](https://github.com/cipherstash/skills/commit/2bbcfe62b5cf72ae10070246d6ab81f3cb280d64))
* **vanta-triage:** require scan evidence before resolving Assess issues ([#458](https://github.com/cipherstash/skills/issues/458)) ([2aee3fd](https://github.com/cipherstash/skills/commit/2aee3fd32956672e92558b9d386f579f39b1be37)), closes [#457](https://github.com/cipherstash/skills/issues/457)


### Documentation

* **contributing:** define skill scratch ownership ([#494](https://github.com/cipherstash/skills/issues/494)) ([9936dce](https://github.com/cipherstash/skills/commit/9936dce79aa708073278bd6c0c6f382764632d96))
* **readme:** explain the ticket and pull request workflows ([#495](https://github.com/cipherstash/skills/issues/495)) ([5f9e554](https://github.com/cipherstash/skills/commit/5f9e554e3f1e62d9a7128e8a0986a8366dcdc830))
* **review:** share finding and verdict rules across language reviews ([#479](https://github.com/cipherstash/skills/issues/479)) ([c1336db](https://github.com/cipherstash/skills/commit/c1336db867a4bb51b511f11cb7a4a9d3716cf743))

## [0.33.0](https://github.com/cipherstash/skills/compare/v0.32.0...v0.33.0) (2026-12-15)


### ⚠ BREAKING CHANGES

* **skills:** simplify ticket and review commands ([#456](https://github.com/cipherstash/skills/issues/456))

### Features

* **implement-tickets:** let a single-ticket session run adopt a worktree ([#425](https://github.com/cipherstash/skills/issues/425)) ([10a06ed](https://github.com/cipherstash/skills/commit/10a06ed6546df72493eb99ec53100e8b02c22315))
* **implement-tickets:** review ticket PRs with review-pr in the session ([#437](https://github.com/cipherstash/skills/issues/437)) ([e7cb305](https://github.com/cipherstash/skills/commit/e7cb305b846f26938d7ecc7d369edbb95720f166))
* **review-fix-loop:** reply on refuted threads and report refutations in the workflow ([#406](https://github.com/cipherstash/skills/issues/406)) ([aaca41a](https://github.com/cipherstash/skills/commit/aaca41a403e211c17d76d8d3c30e8bc90823c8d8))
* **review-pr:** post one review safely and never twice ([#332](https://github.com/cipherstash/skills/issues/332)) ([ae9daae](https://github.com/cipherstash/skills/commit/ae9daaef83a12d41297c28f58aa3361f99086262))
* **review-pr:** review a pull request directly, with report-only ([#330](https://github.com/cipherstash/skills/issues/330)) ([19023cd](https://github.com/cipherstash/skills/commit/19023cde544d2a1d43e64aa2f36dcc4f3fca9262))
* **skills:** coordinate ticket builds and fix loops, verify stacks and guard GitHub pushes ([#449](https://github.com/cipherstash/skills/issues/449)) ([13a8d8e](https://github.com/cipherstash/skills/commit/13a8d8e631cbc66c3537b9a1cae55751ce6c2cf1))
* **skills:** open session run logs before work begins ([#431](https://github.com/cipherstash/skills/issues/431)) ([06bd6b1](https://github.com/cipherstash/skills/commit/06bd6b130a9b8f5bd6cf1238ca87076d0363c604))
* **skills:** simplify ticket and review commands ([#456](https://github.com/cipherstash/skills/issues/456)) ([e91e7e4](https://github.com/cipherstash/skills/commit/e91e7e49e90232391d34e9603b52a9f0fb775a6a))
* **skills:** unify PR authoring and share git instructions ([#453](https://github.com/cipherstash/skills/issues/453)) ([e19e2ba](https://github.com/cipherstash/skills/commit/e19e2ba89cf779ba7eb0cf3aab6c5152089c35b1))
* **using-github:** share one copy of the GitHub scripts ([#427](https://github.com/cipherstash/skills/issues/427)) ([8e4b9ee](https://github.com/cipherstash/skills/commit/8e4b9ee1f36a6ed0d0bf5239cbebc4d43f665f5d))


### Bug Fixes

* **filing-github-issues:** apply only the labels a request names ([#450](https://github.com/cipherstash/skills/issues/450)) ([9b9cdb0](https://github.com/cipherstash/skills/commit/9b9cdb0f10af5ccdce3a35f04b6ddd7c9ea8af1b))
* **implement-tickets:** keep the session run log across resumes ([#433](https://github.com/cipherstash/skills/issues/433)) ([1e4b76d](https://github.com/cipherstash/skills/commit/1e4b76d2345c97c38a19a07ecbf784d55839c2ad))
* **implement-tickets:** publish one complete run report after an interruption ([#451](https://github.com/cipherstash/skills/issues/451)) ([141bc96](https://github.com/cipherstash/skills/commit/141bc96a6e548546b99152750f2b2a4f02fb9708))
* **review-fix-loop:** let CI run the checks in a session fix round ([#443](https://github.com/cipherstash/skills/issues/443)) ([30ef10d](https://github.com/cipherstash/skills/commit/30ef10d44a0f81a1e6b7be980b68928b8fb489da))
* **review-fix-loop:** open the session log before the first audit ([#432](https://github.com/cipherstash/skills/issues/432)) ([ad52de2](https://github.com/cipherstash/skills/commit/ad52de2fc29e174698f7fd7a3e3ef2f4d65a03b4))
* **review-fix-loop:** publish citations and structured outcomes ([#430](https://github.com/cipherstash/skills/issues/430)) ([5a4593f](https://github.com/cipherstash/skills/commit/5a4593ffb7f80a150bc40b16766a28f7a65d67d5))
* **review-fix:** reuse a clean checkout at the PR head ([#455](https://github.com/cipherstash/skills/issues/455)) ([9cb25c5](https://github.com/cipherstash/skills/commit/9cb25c5415b7789df127e59fb173103cd91bee25))
* **review-pr:** report a reply that never posted on a later run ([#438](https://github.com/cipherstash/skills/issues/438)) ([002f019](https://github.com/cipherstash/skills/commit/002f0199dd4caf1f74533218470fe25bfbc786be))
* **rust:** allow routines to invoke deprecated aliases by name ([#407](https://github.com/cipherstash/skills/issues/407)) ([564e719](https://github.com/cipherstash/skills/commit/564e719ccfb9926e4241edd0d3fa187661657403)), closes [#408](https://github.com/cipherstash/skills/issues/408)
* **skills:** fall back to gh when a GitHub MCP tool is missing ([#415](https://github.com/cipherstash/skills/issues/415)) ([cf16633](https://github.com/cipherstash/skills/commit/cf16633c93588f72c7f472cd52ed79f0fef65aa6))
* **skills:** reach GitHub only through gh when opening pull requests and filing issues ([#426](https://github.com/cipherstash/skills/issues/426)) ([7cfce2c](https://github.com/cipherstash/skills/commit/7cfce2cec6fa80031bb68984b1a6f64336e1ee30))
* **skills:** share GitHub rules across published skills ([#442](https://github.com/cipherstash/skills/issues/442)) ([f6fe001](https://github.com/cipherstash/skills/commit/f6fe0017cffc8f6021d34991c7e9762a6a4d9591))
* **vanta-remediate:** use gh for every pull request step ([#414](https://github.com/cipherstash/skills/issues/414)) ([0119d17](https://github.com/cipherstash/skills/commit/0119d17a65fd782ed45be1e6d2a686f63f0120d9))

## [0.32.0](https://github.com/cipherstash/skills/compare/v0.31.0...v0.32.0) (2026-12-11)


### Features

* **check-guides:** generate Go and TypeScript guides from shared policy ([#393](https://github.com/cipherstash/skills/issues/393)) ([1b8c591](https://github.com/cipherstash/skills/commit/1b8c591e5166c47eec04fc01e61955827858b668))
* **plugin:** release the Rust skills and remove the bundled rust-engineer ([#298](https://github.com/cipherstash/skills/issues/298)) ([69c8cb5](https://github.com/cipherstash/skills/commit/69c8cb57b32f3d6e382caddacfae12e4142885b2))
* **review-fix-loop:** compose the loop from the published review skills ([#392](https://github.com/cipherstash/skills/issues/392)) ([c4bf716](https://github.com/cipherstash/skills/commit/c4bf7165205fca28e0d94470d0e39b5e38df55fa))
* **review-fix-loop:** the workflow script starts every audit and fix agent ([#373](https://github.com/cipherstash/skills/issues/373)) ([c7eeb4a](https://github.com/cipherstash/skills/commit/c7eeb4aafe57d68f933d2e528e2c5c7df2327e4a))
* **rust-practices:** add the first slice with errors, unsafe and FFI, and the Rust check suite ([#294](https://github.com/cipherstash/skills/issues/294)) ([d4a8378](https://github.com/cipherstash/skills/commit/d4a8378b0908cb7c558befe28718714338fa5b12))
* **rust-practices:** add the remaining references and fold in the three Rust skills ([#295](https://github.com/cipherstash/skills/issues/295)) ([c987e29](https://github.com/cipherstash/skills/commit/c987e29185846333f40fb8735fe05d80a6fc0510))
* **rust-review:** add the first slice with error handling, unsafe and FFI, and a seeded-defect fixture ([#296](https://github.com/cipherstash/skills/issues/296)) ([cd21c47](https://github.com/cipherstash/skills/commit/cd21c475012948c06a479ad8066e1ce7d6c79ec3))
* **rust-review:** review all eleven areas and compare CI with the check suite ([#297](https://github.com/cipherstash/skills/issues/297)) ([335c77b](https://github.com/cipherstash/skills/commit/335c77bfe5d67ba27034796742bc7b2edc7d5e7a))


### Bug Fixes

* **review-fix-loop:** clarify GitHub thread API paths ([#403](https://github.com/cipherstash/skills/issues/403)) ([655fe33](https://github.com/cipherstash/skills/commit/655fe337df3b0cf5552e17bea7958ff23fcf6671))
* **review-fix-loop:** default to one pass and bound post-push waits ([#401](https://github.com/cipherstash/skills/issues/401)) ([5a3e9a7](https://github.com/cipherstash/skills/commit/5a3e9a7432f9a8da511b9edbc928d3d3463da667))
* **skills:** standardize temporary file locations ([#375](https://github.com/cipherstash/skills/issues/375)) ([c136d42](https://github.com/cipherstash/skills/commit/c136d42f928e53dabc64f7327b9cf2db21cf3430))

## [0.31.0](https://github.com/cipherstash/skills/compare/v0.30.1...v0.31.0) (2026-12-09)


### Features

* **implement-tickets:** stop bumping the version on the feature PR ([#355](https://github.com/cipherstash/skills/issues/355)) ([e0b6c6d](https://github.com/cipherstash/skills/commit/e0b6c6dc49db15be52138b65121b16ba7ea10482))
* **release:** release with release-please and drop the per-PR version bump ([#345](https://github.com/cipherstash/skills/issues/345)) ([d77d9be](https://github.com/cipherstash/skills/commit/d77d9be448001c5407cb56ee400ccdab6a688efd)), closes [#341](https://github.com/cipherstash/skills/issues/341) [#343](https://github.com/cipherstash/skills/issues/343) [#344](https://github.com/cipherstash/skills/issues/344)

## 0.24.0

### Upgrade notes

Release 0.24.0 replaced `typescript-pro` with `typescript-practices` and `typescript-review`. If you installed `typescript-pro` from release 0.13.0 or later, before 0.24.0, run `claude plugin uninstall typescript-pro@company`. Keeping the retired plugin installed causes a load error.

## 0.18.1

### Upgrade notes

Releases 0.13.0 to 0.18.0 installed `typescript-pro` as a dependency, and 0.18.1 stopped installing it. If Claude Code reports `cannot determine orphans`, uninstall the retired plugin first with `claude plugin uninstall typescript-pro@company`. If you want to remove other unused dependencies, preview them with `claude plugin prune --dry-run`, then run `claude plugin prune`.

## 0.15.0

### Upgrade notes

Release 0.15.0 replaced the bundled `golang-pro` plugin with `golang-practices` and `golang-review`. If you installed `golang-pro` before release 0.15.0, run `claude plugin uninstall golang-pro@company`.

## 0.8.0

### Upgrade notes

Release 0.8.0 renamed three review skills: `address-code-review` to `review-fix`, `audit-pr-feedback` to `review-audit`, and `cross-check-review-findings` to `review-cross-check`. Use their new names from release 0.10.0 onward. The migration guide's [Renamed skills](../../docs/migration.md#renamed-skills) table lists them.
